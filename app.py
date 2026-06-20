from flask import Flask, render_template, request, jsonify, send_from_directory, Response
from pathlib import Path
import json
import os
import csv
import io
import math
import time
import secrets
import re
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

try:
    from dotenv import load_dotenv
except Exception:  # python-dotenv chưa cài thì app vẫn chạy được
    def load_dotenv(*args, **kwargs):
        return False

try:
    from openai import OpenAI
except Exception:  # openai chưa cài thì tự động fallback AI nội bộ
    OpenAI = None


app = Flask(__name__)
BASE_DIR = Path(__file__).parent
# Luôn đọc file .env nằm cùng thư mục app.py, kể cả khi chạy lệnh từ thư mục khác.
load_dotenv(BASE_DIR / ".env")
DB_PATH = BASE_DIR / "data" / "db.json"
SESSIONS = {}

# Cấu hình AI thật.
# AI_PROVIDER=openai hoặc gemini.
# Với Gemini, dự án dùng lớp tương thích OpenAI của Gemini API nên không cần đổi nhiều code.
AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").strip().lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
GEMINI_BASE_URL = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/").strip()

if AI_PROVIDER == "gemini":
    REAL_AI_PROVIDER = "Gemini"
    REAL_AI_API_KEY = GEMINI_API_KEY or OPENAI_API_KEY
    REAL_AI_MODEL = GEMINI_MODEL
    REAL_AI_BASE_URL = GEMINI_BASE_URL
else:
    REAL_AI_PROVIDER = "OpenAI"
    REAL_AI_API_KEY = OPENAI_API_KEY
    REAL_AI_MODEL = OPENAI_MODEL
    REAL_AI_BASE_URL = OPENAI_BASE_URL

REAL_AI_ENABLED = bool(REAL_AI_API_KEY and OpenAI)
if REAL_AI_ENABLED:
    if REAL_AI_BASE_URL:
        openai_client = OpenAI(api_key=REAL_AI_API_KEY, base_url=REAL_AI_BASE_URL)
    else:
        openai_client = OpenAI(api_key=REAL_AI_API_KEY)
else:
    openai_client = None
LAST_REAL_AI_ERROR = ""

ROLE_PERMISSIONS = {
    "student": [
        "ai:chat", "profile:update", "course:view", "course:enroll",
        "learning:view", "roadmap:view", "myplan:view", "ai:action"
    ],
    "teacher": [
        "ai:chat", "teacher:ai", "teacher:studio", "course:view", "course:create",
        "course:own_manage", "student:view_basic", "roadmap:view", "ai:action"
    ],
    "admin": [
        "ai:chat", "admin:ai", "admin:control", "profile:update", "course:view", "course:create",
        "course:approve", "course:manage_all", "course:delete", "user:view", "user:manage",
        "user:lock", "user:role", "report:view", "system:stats", "roadmap:view",
        "learning:view", "course:enroll", "myplan:view", "ai:action", "teacher:studio"
    ]
}

STOPWORDS = set("và là của cho với tôi em anh chị muốn cần học khóa khoa hoc the a an to for of in on and or be can should".split())
SYNONYMS = {
    "web": ["website", "frontend", "backend", "fullstack"],
    "fullstack": ["frontend", "backend", "api", "database", "project"],
    "frontend": ["html", "css", "javascript", "react", "ui"],
    "backend": ["nodejs", "express", "api", "database", "authentication"],
    "ai": ["machine learning", "deep learning", "model", "python"],
    "data": ["python", "pandas", "analysis", "visualization"],
    "mobile": ["flutter", "dart", "android", "ios"],
    "design": ["ui", "ux", "figma", "prototype"],
    "security": ["owasp", "authentication", "authorization", "secure coding"],
}

def read_db():
    return json.loads(DB_PATH.read_text(encoding="utf-8"))

def write_db(db):
    DB_PATH.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")

def safe_user(user):
    if not user:
        return None
    data = {k: v for k, v in user.items() if k != "password"}
    data["permissions"] = ROLE_PERMISSIONS.get(user.get("role"), [])
    return data

def now_iso():
    return datetime.utcnow().isoformat() + "Z"

def add_event(db, event_type, user_id):
    db.setdefault("events", []).append({"type": event_type, "userId": user_id, "time": now_iso()})

def get_current_user():
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "").strip()
    if not token or token not in SESSIONS:
        return None
    db = read_db()
    return next((u for u in db["users"] if u["id"] == SESSIONS[token]), None)

def has_permission(user, permission):
    return bool(user and permission in ROLE_PERMISSIONS.get(user.get("role"), []))

def require_permission(permission):
    user = get_current_user()
    if not user:
        return None, (jsonify({"message": "Chưa đăng nhập"}), 401)
    if not has_permission(user, permission):
        return None, (jsonify({
            "message": "Tài khoản của bạn không có quyền thực hiện chức năng này",
            "requiredPermission": permission,
            "currentRole": user.get("role")
        }), 403)
    return user, None


def verify_password(stored_password, input_password):
    """Hỗ trợ cả mật khẩu cũ dạng text và mật khẩu mới đã hash."""
    if not stored_password:
        return False
    if str(stored_password).startswith(("pbkdf2:", "scrypt:")):
        return check_password_hash(stored_password, input_password or "")
    return stored_password == (input_password or "")

def hash_password(password):
    return generate_password_hash(password or "")

def migrate_plain_passwords(db):
    changed = False
    for u in db.get("users", []):
        pwd = str(u.get("password", ""))
        if pwd and not pwd.startswith(("pbkdf2:", "scrypt:")):
            u["password"] = hash_password(pwd)
            changed = True
    if changed:
        write_db(db)

def normalize_text(text):
    text = str(text or "").lower()
    # lightweight Vietnamese normalization by removing common marks via replacements
    replacements = {
        "à":"a","á":"a","ạ":"a","ả":"a","ã":"a","â":"a","ầ":"a","ấ":"a","ậ":"a","ẩ":"a","ẫ":"a","ă":"a","ằ":"a","ắ":"a","ặ":"a","ẳ":"a","ẵ":"a",
        "è":"e","é":"e","ẹ":"e","ẻ":"e","ẽ":"e","ê":"e","ề":"e","ế":"e","ệ":"e","ể":"e","ễ":"e",
        "ì":"i","í":"i","ị":"i","ỉ":"i","ĩ":"i",
        "ò":"o","ó":"o","ọ":"o","ỏ":"o","õ":"o","ô":"o","ồ":"o","ố":"o","ộ":"o","ổ":"o","ỗ":"o","ơ":"o","ờ":"o","ớ":"o","ợ":"o","ở":"o","ỡ":"o",
        "ù":"u","ú":"u","ụ":"u","ủ":"u","ũ":"u","ư":"u","ừ":"u","ứ":"u","ự":"u","ử":"u","ữ":"u",
        "ỳ":"y","ý":"y","ỵ":"y","ỷ":"y","ỹ":"y","đ":"d"
    }
    for a, b in replacements.items():
        text = text.replace(a, b)
    text = re.sub(r"[^a-z0-9+#.\- ]", " ", text)
    return text

def tokenize(text):
    return [t for t in normalize_text(text).split() if t and t not in STOPWORDS]

def expand(tokens):
    out = []
    for t in tokens:
        out.append(t)
        for syn in SYNONYMS.get(t, []):
            out.extend(tokenize(syn))
    return out

def user_doc(user):
    return " ".join([str(user.get("major","")), str(user.get("level","")), str(user.get("careerTarget","")), str(user.get("goal","")), str(user.get("learningStyle",""))] + user.get("skills", []) + user.get("interests", []))

def course_doc(course):
    return " ".join([course.get("title",""), course.get("category",""), course.get("level",""), course.get("description","")] + course.get("tags", []) + course.get("outcomes", []))

def cosine(a, b):
    dot = sum(x*y for x, y in zip(a, b))
    na = math.sqrt(sum(x*x for x in a))
    nb = math.sqrt(sum(y*y for y in b))
    return 0 if not na or not nb else dot/(na*nb)

def build_vocab(docs):
    vocab = {}
    for doc in docs:
        for token in expand(tokenize(doc)):
            if token not in vocab:
                vocab[token] = len(vocab)
    return vocab

def vectorize(tokens, vocab, idfs):
    counts = {}
    for t in tokens:
        counts[t] = counts.get(t, 0) + 1
    total = len(tokens) or 1
    vec = [0.0] * len(vocab)
    for t, c in counts.items():
        if t in vocab:
            vec[vocab[t]] = (c / total) * idfs.get(t, 1)
    return vec

def calc_idf(tokens_list):
    vals = {}
    n = len(tokens_list) or 1
    for tokens in tokens_list:
        for t in set(tokens):
            vals[t] = vals.get(t, 0) + 1
    return {t: math.log((n + 1) / (df + 1)) + 1 for t, df in vals.items()}

def level_fit(user_level, course_level):
    rank = {"beginner": 1, "intermediate": 2, "advanced": 3}
    diff = abs(rank.get(user_level, 1) - rank.get(course_level, 1))
    return 1 if diff == 0 else 0.55 if diff == 1 else 0.2

DEFAULT_AI_WEIGHTS = {
    "semantic": 0.40,
    "category": 0.18,
    "level": 0.14,
    "rating": 0.10,
    "popularity": 0.08,
    "skillMatch": 0.10
}

def get_ai_weights(db):
    settings = db.setdefault("systemSettings", {})
    weights = settings.get("aiWeights") or DEFAULT_AI_WEIGHTS.copy()
    clean = {}
    for key, default in DEFAULT_AI_WEIGHTS.items():
        try:
            clean[key] = max(0, float(weights.get(key, default)))
        except Exception:
            clean[key] = default
    total = sum(clean.values()) or 1
    return {k: v / total for k, v in clean.items()}

def matched_and_missing_skills(user, course):
    user_tokens = set(expand(tokenize(" ".join(user.get("skills", []) + user.get("interests", []) + [user.get("goal", "")]))))
    course_tokens = set(expand(tokenize(" ".join(course.get("tags", []) + course.get("outcomes", []) + [course.get("title", ""), course.get("description", "")]))))
    matched = sorted([t for t in user_tokens if t in course_tokens])[:8]
    target_skills = [t for t in course.get("tags", []) if t not in user_tokens]
    missing = list(dict.fromkeys(target_skills))[:8]
    return matched, missing

def recommendation_explanation(user, course, score, factors, matched, missing):
    pieces = []
    if factors.get("category", 0) >= 1:
        pieces.append(f"khóa học thuộc đúng lĩnh vực {category_label(course.get('category'))}")
    if factors.get("level", 0) >= 0.9:
        pieces.append("cấp độ phù hợp với trình độ hiện tại")
    if matched:
        pieces.append("trùng với kỹ năng/sở thích: " + ", ".join(matched[:4]))
    if missing:
        pieces.append("giúp bổ sung kỹ năng còn thiếu: " + ", ".join(missing[:4]))
    if factors.get("rating", 0) >= 0.9:
        pieces.append("khóa học có đánh giá cao")
    if not pieces:
        pieces.append("nội dung khóa học có độ tương đồng với mục tiêu học tập")
    return f"AI chấm {score}/100 vì " + "; ".join(pieces) + "."

def category_label(value):
    return {"web":"Web", "data":"Data", "ai":"AI", "design":"UI/UX", "security":"Security", "mobile":"Mobile"}.get(value, value or "khác")

def recommendations(user, courses, enrollments, db=None):
    approved = [c for c in courses if c.get("status") == "approved"]
    docs = [user_doc(user)] + [course_doc(c) for c in approved]
    toks = [expand(tokenize(d)) for d in docs]
    vocab = build_vocab(docs)
    idfs = calc_idf(toks)
    user_vec = vectorize(toks[0], vocab, idfs)
    enrolled = {e["courseId"] for e in enrollments if e["userId"] == user["id"]}
    weights = get_ai_weights(db or {"systemSettings": {}})
    results = []
    for i, c in enumerate(approved):
        sem = cosine(user_vec, vectorize(toks[i+1], vocab, idfs))
        category = 1 if c.get("category") == user.get("major") else 0
        level = level_fit(user.get("level"), c.get("level"))
        rating = min(1, float(c.get("rating", 0)) / 5)
        popularity = min(1, math.log(float(c.get("students", 0)) + 1) / math.log(1500))
        matched, missing = matched_and_missing_skills(user, c)
        skill_match = min(1, len(matched) / 4)
        already = 0.18 if c["id"] in enrolled else 0
        factors = {
            "semantic": round(sem, 3),
            "category": category,
            "level": round(level, 3),
            "rating": round(rating, 3),
            "popularity": round(popularity, 3),
            "skillMatch": round(skill_match, 3)
        }
        raw = sum(weights[k] * factors[k] for k in weights) - already
        score = round(max(0, min(1, raw)) * 100)
        reasons = []
        if category: reasons.append("Cùng lĩnh vực")
        if sem > 0.10: reasons.append("Nội dung giống hồ sơ")
        if level > 0.9: reasons.append("Phù hợp trình độ")
        if matched: reasons.append("Trùng kỹ năng: " + ", ".join(matched[:3]))
        if missing: reasons.append("Bổ sung kỹ năng: " + ", ".join(missing[:3]))
        if rating > 0.94: reasons.append("Đánh giá cao")
        if c["id"] in enrolled: reasons.append("Đã đăng ký")
        item = dict(c)
        item["ai"] = {
            "score": score,
            "reasons": reasons,
            "factors": factors,
            "weights": weights,
            "matchedSkills": matched,
            "missingSkills": missing,
            "explanation": recommendation_explanation(user, c, score, factors, matched, missing),
            "nextAction": "Nên ưu tiên học ngay" if score >= 75 else "Phù hợp để học tiếp" if score >= 55 else "Nên học sau"
        }
        results.append(item)
    return sorted(results, key=lambda x: x["ai"]["score"], reverse=True)

def log_recommendation_history(db, user, recs, source="manual"):
    history = db.setdefault("recommendationHistory", [])
    record = {
        "id": "rh" + str(int(time.time() * 1000)),
        "userId": user["id"],
        "userName": user.get("name"),
        "source": source,
        "createdAt": now_iso(),
        "items": [{
            "courseId": c["id"],
            "courseTitle": c["title"],
            "score": c.get("ai", {}).get("score"),
            "reasons": c.get("ai", {}).get("reasons", [])[:4]
        } for c in recs[:5]]
    }
    history.append(record)
    return record

def ai_mentor_tip(user, db):
    recs = recommendations(user, db["courses"], db["enrollments"], db)
    enrolls = [e for e in db.get("enrollments", []) if e.get("userId") == user["id"]]
    current = next((e for e in enrolls if e.get("status") != "completed"), None)
    if current:
        course = next((c for c in db.get("courses", []) if c["id"] == current["courseId"]), None)
        if course:
            completed = set(current.get("completedLessons", []))
            for module in course.get("modules", []):
                for lesson in module.get("lessons", []):
                    if lesson not in completed:
                        return {
                            "title": "AI Mentor hôm nay",
                            "message": f"Hôm nay bạn nên học bài '{lesson}' trong khóa {course['title']}. Tiến độ hiện tại là {current.get('progress',0)}%, hãy hoàn thành thêm 1 bài và ghi chú lại kiến thức chính.",
                            "courseId": course["id"]
                        }
    if recs:
        return {
            "title": "AI Mentor hôm nay",
            "message": f"Bạn nên bắt đầu với khóa {recs[0]['title']} vì {recs[0]['ai']['explanation']}",
            "courseId": recs[0]["id"]
        }
    return {"title": "AI Mentor hôm nay", "message": "Hãy cập nhật hồ sơ AI để nhận gợi ý chính xác hơn.", "courseId": None}

def learning_analysis(user, db):
    recs = recommendations(user, db["courses"], db["enrollments"], db)
    gap = skill_gap(user, db)
    assess = assessment(user, db)
    return {
        "profile": {
            "name": user.get("name"),
            "careerTarget": user.get("careerTarget"),
            "major": user.get("major"),
            "level": user.get("level"),
            "hoursPerWeek": user.get("hoursPerWeek", 8),
            "learningStyle": user.get("learningStyle", "project")
        },
        "assessment": assess,
        "recommendations": recs[:5],
        "learningPath": learning_path(user, recs, gap),
        "mentor": ai_mentor_tip(user, db),
        "charts": {
            "skillDone": len([g for g in gap if g["status"] == "done"]),
            "skillMissing": len([g for g in gap if g["status"] == "missing"]),
            "topScores": [{"title": c["title"], "score": c["ai"]["score"]} for c in recs[:5]]
        }
    }

def skill_gap(user, db):
    target = user.get("careerTarget") or "Web Fullstack Developer"
    required = db["careerRoadmaps"].get(target, db["careerRoadmaps"]["Web Fullstack Developer"])
    have = set(expand(tokenize(" ".join(user.get("skills", []) + user.get("interests", []) + [user.get("goal","")]))))
    return [{"skill": s, "status": "done" if s in have else "missing"} for s in required]

def assessment(user, db):
    gap = skill_gap(user, db)
    done = len([g for g in gap if g["status"] == "done"])
    readiness = round(done / max(1, len(gap)) * 100)
    return {
        "target": user.get("careerTarget"),
        "readiness": readiness,
        "levelText": "Sẵn sàng học nâng cao" if readiness >= 70 else "Có nền tảng, cần bổ sung kỹ năng lõi" if readiness >= 40 else "Cần học nền tảng trước",
        "strengths": [g["skill"] for g in gap if g["status"] == "done"],
        "weaknesses": [g["skill"] for g in gap if g["status"] == "missing"],
        "skillGap": gap
    }

def learning_path(user, recs, gap):
    missing = {g["skill"] for g in gap if g["status"] == "missing"}
    rank = {"beginner": 1, "intermediate": 2, "advanced": 3}
    def sort_key(c):
        hits = len([t for t in c.get("tags", []) if t in missing])
        return (-hits, rank.get(c.get("level"), 1), -c["ai"]["score"])
    sorted_courses = sorted(recs, key=sort_key)[:6]
    return [{
        "step": i+1,
        "courseId": c["id"],
        "title": c["title"],
        "level": c["level"],
        "duration": c["duration"],
        "score": c["ai"]["score"],
        "reason": ", ".join(c["ai"]["reasons"]) or "Phù hợp hồ sơ",
        "outcome": (c.get("outcomes") or ["Hoàn thành kỹ năng"])[0]
    } for i, c in enumerate(sorted_courses)]

def create_plan(user, db):
    recs = recommendations(user, db["courses"], db["enrollments"], db)
    gap = skill_gap(user, db)
    path = learning_path(user, recs, gap)
    assess = assessment(user, db)
    expanded_path = []
    if path:
        for i in range(8):
            base = dict(path[i % len(path)])
            base["step"] = i + 1
            expanded_path.append(base)
    else:
        expanded_path = [{"step": i+1, "title": "Cập nhật hồ sơ AI", "outcome": "Có dữ liệu để cá nhân hóa", "reason": "Thiếu dữ liệu", "level": user.get("level", "beginner"), "duration": 1, "score": 0, "courseId": None} for i in range(8)]
    return {
        "id": "plan" + str(int(time.time() * 1000)),
        "userId": user["id"],
        "target": user.get("careerTarget"),
        "readiness": assess["readiness"],
        "levelText": assess["levelText"],
        "skillGap": gap,
        "roadmap": path,
        "recommendedCourses": [{"id": c["id"], "title": c["title"], "score": c["ai"]["score"], "level": c["level"], "duration": c["duration"], "explanation": c["ai"].get("explanation", "")} for c in recs[:5]],
        "weeklyTasks": [{
            "week": i+1,
            "title": f"Tuần {i+1}: {p['title']}",
            "tasks": [f"Học nội dung chính của khóa {p['title']}", "Ghi chú kiến thức quan trọng", "Làm quiz kiểm tra nhanh", "Hỏi AI Mentor nếu chưa hiểu bài"],
            "expectedOutcome": p["outcome"]
        } for i, p in enumerate(expanded_path)],
        "createdAt": now_iso()
    }

def stats(db):
    by_category = {}
    for c in db["courses"]:
        by_category[c["category"]] = by_category.get(c["category"], 0) + 1
    avg_rating = round(sum(float(c.get("rating", 0)) for c in db["courses"]) / max(1, len(db["courses"])), 2)
    return {
        "totalUsers": len(db["users"]),
        "totalCourses": len(db["courses"]),
        "totalEnrollments": len(db["enrollments"]),
        "totalConversations": len(db.get("aiConversations", [])),
        "avgRating": avg_rating,
        "byCategory": by_category,
        "topCourses": sorted(db["courses"], key=lambda c: c.get("students", 0), reverse=True)[:5],
        "events": list(reversed(db.get("events", [])[-10:]))
    }

def course_completion_stats(db, course_id):
    enrolls = [e for e in db["enrollments"] if e["courseId"] == course_id]
    total = len(enrolls)
    avg = round(sum(e.get("progress", 0) for e in enrolls) / total) if total else 0
    completed = len([e for e in enrolls if e.get("status") == "completed" or e.get("progress", 0) >= 100])
    return {"total": total, "avgProgress": avg, "completed": completed, "completionRate": round(completed/total*100) if total else 0}

def risk_learners(db):
    rows = []
    for e in db["enrollments"]:
        if e.get("progress", 0) < 30:
            user = next((u for u in db["users"] if u["id"] == e["userId"]), None)
            course = next((c for c in db["courses"] if c["id"] == e["courseId"]), None)
            if user and course:
                rows.append({"enrollmentId": e["id"], "progress": e.get("progress",0), "user": safe_user(user), "course": course})
    return rows

def smart_admin_report(db):
    s = stats(db)
    risks = risk_learners(db)
    low = []
    for c in db["courses"]:
        cs = course_completion_stats(db, c["id"])
        if cs["total"] > 0 and cs["avgProgress"] < 50:
            low.append({"id": c["id"], "title": c["title"], "avgProgress": cs["avgProgress"], "enrollments": cs["total"]})
    return {
        "title": "AI Admin Control Report",
        "generatedAt": now_iso(),
        "summary": f"Hệ thống có {s['totalUsers']} người dùng, {s['totalCourses']} khóa học, {s['totalEnrollments']} lượt đăng ký. AI phát hiện {len(risks)} lượt học có nguy cơ bỏ dở.",
        "stats": s,
        "riskLearners": risks[:10],
        "lowProgressCourses": low[:10],
        "suggestions": [
            "Bổ sung quiz ngắn cho các khóa có tiến độ trung bình thấp.",
            "Gửi nhắc học hoặc gợi ý bài dễ hơn cho người học dưới 30% tiến độ.",
            "Ưu tiên duyệt khóa học có tag trùng kỹ năng còn thiếu của nhiều người học.",
            "Yêu cầu giảng viên thêm outcomes, chương học và bài tập thực hành rõ ràng."
        ]
    }


def add_audit(db, actor, action, target):
    db.setdefault("auditLogs", []).append({
        "id": "audit" + str(int(time.time() * 1000)),
        "actorId": actor.get("id") if actor else "system",
        "actorName": actor.get("name") if actor else "System",
        "action": action,
        "target": target,
        "time": now_iso()
    })

def unread_notifications(db, user_id):
    return [n for n in db.get("notifications", []) if n.get("userId") == user_id and not n.get("read")]

def student_dashboard_data(user, db):
    enrolls = [e for e in db.get("enrollments", []) if e.get("userId") == user["id"]]
    active = [e for e in enrolls if e.get("status") != "completed"]
    completed = [e for e in enrolls if e.get("progress", 0) >= 100]
    avg_progress = round(sum(e.get("progress", 0) for e in enrolls) / max(1, len(enrolls)))
    courses = []
    next_lessons = []
    for e in enrolls:
        c = next((x for x in db.get("courses", []) if x["id"] == e["courseId"]), None)
        if not c: 
            continue
        courses.append({"enrollment": e, "course": c})
        completed_lessons = set(e.get("completedLessons", []))
        for m in c.get("modules", []):
            for lesson in m.get("lessons", []):
                if lesson not in completed_lessons:
                    next_lessons.append({"courseId": c["id"], "courseTitle": c["title"], "module": m["title"], "lesson": lesson})
                    break
            if next_lessons and next_lessons[-1]["courseId"] == c["id"]:
                break
    plan = next((p for p in reversed(db.get("aiPlans", [])) if p.get("userId") == user["id"]), None)
    return {
        "kpis": {
            "enrolledCourses": len(enrolls),
            "activeCourses": len(active),
            "completedCourses": len(completed),
            "avgProgress": avg_progress,
            "unreadNotifications": len(unread_notifications(db, user["id"]))
        },
        "courses": courses,
        "nextLessons": next_lessons[:5],
        "aiPlan": plan,
        "notifications": [n for n in db.get("notifications", []) if n.get("userId") == user["id"]][-5:]
    }

def teacher_dashboard_data(user, db):
    courses = [c for c in db.get("courses", []) if c.get("teacherId") == user["id"] or c.get("teacherName") == user["name"]]
    course_ids = {c["id"] for c in courses}
    enrolls = [e for e in db.get("enrollments", []) if e.get("courseId") in course_ids]
    avg_progress = round(sum(e.get("progress", 0) for e in enrolls) / max(1, len(enrolls)))
    return {
        "kpis": {
            "myCourses": len(courses),
            "totalStudents": len(enrolls),
            "avgProgress": avg_progress,
            "pendingCourses": len([c for c in courses if c.get("status") == "pending"])
        },
        "courses": [{**c, "stats": course_completion_stats(db, c["id"])} for c in courses],
        "recentEnrollments": enrolls[-8:]
    }

def admin_dashboard_data(user, db):
    s = stats(db)
    pending_courses = [c for c in db.get("courses", []) if c.get("status") == "pending"]
    locked_users = [u for u in db.get("users", []) if u.get("status") == "locked"]
    return {
        "kpis": {
            "totalUsers": s["totalUsers"],
            "totalCourses": s["totalCourses"],
            "totalEnrollments": s["totalEnrollments"],
            "pendingCourses": len(pending_courses),
            "lockedUsers": len(locked_users),
            "aiConversations": s.get("totalConversations", 0)
        },
        "smartReport": smart_admin_report(db),
        "auditLogs": list(reversed(db.get("auditLogs", [])[-12:])),
        "pendingCourses": pending_courses[:8]
    }

def detect_intent(message):
    m = normalize_text(message)
    # Các intent phổ biến trong demo đồ án
    if re.search(r"(chao|xin chao|hello|hi|ban khoe khong|khoe khong)", m):
        return "greeting"
    if re.search(r"tu van hoc tap|tu van|mentor|dinh huong|hoc nhu the nao|cach hoc|phuong phap hoc|nen bat dau", m):
        return "learning_advice"
    if re.search(r"lo trinh|roadmap|ke hoach|hoc gi truoc|lap ke hoach", m):
        return "create_roadmap"
    if re.search(r"goi y|de xuat|khoa hoc phu hop|nen hoc gi|khoa nao", m):
        return "recommend_course"
    if re.search(r"skill gap|ky nang thieu|con thieu|danh gia nang luc|assessment", m):
        return "skill_gap"
    if re.search(r"giai thich|la gi|hieu|bai hoc|concept", m):
        return "explain_lesson"
    if re.search(r"quiz|cau hoi|kiem tra|trac nghiem|de thi", m):
        return "generate_quiz"
    if re.search(r"bao cao|tom tat|report|xuat", m):
        return "generate_report"
    if re.search(r"giang vien|tao khoa hoc|thiet ke khoa hoc|syllabus", m):
        return "teacher_support"
    if re.search(r"admin|thong ke|quan tri|dashboard", m):
        return "admin_support"
    if re.search(r"loi|khong chay|bug|sua", m):
        return "technical_support"
    return "general_support"

def extract_topic(message, user):
    m = normalize_text(message)
    for c in ["web","ai","data","mobile","design","security","react","javascript","nodejs","database","mysql","fullstack","python"]:
        if c in m:
            return c
    return user.get("major", "web")

def real_ai_status():
    if REAL_AI_ENABLED:
        return {
            "enabled": True,
            "provider": REAL_AI_PROVIDER,
            "model": REAL_AI_MODEL,
            "baseUrl": REAL_AI_BASE_URL or "default"
        }
    if not REAL_AI_API_KEY:
        if AI_PROVIDER == "gemini":
            reason = "Chưa cấu hình GEMINI_API_KEY trong file .env"
        else:
            reason = "Chưa cấu hình OPENAI_API_KEY trong file .env"
    elif not OpenAI:
        reason = "Chưa cài thư viện openai. Hãy chạy pip install -r requirements.txt"
    else:
        reason = "AI thật chưa khả dụng"
    return {
        "enabled": False,
        "provider": "Internal AI Engine",
        "requestedProvider": REAL_AI_PROVIDER,
        "model": "local-rule-content-based",
        "reason": reason
    }

def compact_course_context(courses, limit=6):
    rows = []
    for c in (courses or [])[:limit]:
        rows.append({
            "id": c.get("id"),
            "title": c.get("title"),
            "category": c.get("category"),
            "level": c.get("level"),
            "duration": c.get("duration"),
            "rating": c.get("rating"),
            "students": c.get("students"),
            "tags": c.get("tags", [])[:8],
            "outcomes": c.get("outcomes", [])[:5],
            "aiScore": c.get("ai", {}).get("score"),
            "aiExplanation": c.get("ai", {}).get("explanation", "")
        })
    return rows

def compact_user_context(user, assess=None):
    assess = assess or {}
    return {
        "id": user.get("id"),
        "name": user.get("name"),
        "role": user.get("role"),
        "major": user.get("major"),
        "level": user.get("level"),
        "careerTarget": user.get("careerTarget"),
        "goal": user.get("goal"),
        "hoursPerWeek": user.get("hoursPerWeek"),
        "learningStyle": user.get("learningStyle"),
        "skills": user.get("skills", []),
        "interests": user.get("interests", []),
        "readiness": assess.get("readiness"),
        "strengths": assess.get("strengths", []),
        "weaknesses": assess.get("weaknesses", [])
    }

def openai_text_response(prompt, temperature=0.45):
    """Gọi AI thật qua OpenAI SDK.
    - OpenAI: ưu tiên Responses API.
    - Gemini: dùng OpenAI-compatible Chat Completions endpoint.
    Nếu lỗi sẽ lưu lỗi vào LAST_REAL_AI_ERROR và fallback AI nội bộ.
    """
    global LAST_REAL_AI_ERROR
    LAST_REAL_AI_ERROR = ""
    if not openai_client:
        LAST_REAL_AI_ERROR = real_ai_status().get("reason", "AI client chưa sẵn sàng")
        return None
    try:
        # Gemini/OpenAI-compatible provider dùng Chat Completions để tương thích chắc hơn.
        if AI_PROVIDER == "gemini" or REAL_AI_BASE_URL:
            response = openai_client.chat.completions.create(
                model=REAL_AI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=700
            )
            text = response.choices[0].message.content.strip()
            if text:
                return text
            LAST_REAL_AI_ERROR = f"{REAL_AI_PROVIDER} trả về rỗng"
            return None

        # OpenAI chính thức: SDK mới có Responses API.
        if hasattr(openai_client, "responses"):
            response = openai_client.responses.create(
                model=REAL_AI_MODEL,
                input=prompt,
                temperature=temperature,
                max_output_tokens=700
            )
            text = getattr(response, "output_text", None)
            if text and str(text).strip():
                return str(text).strip()
            chunks = []
            for item in getattr(response, "output", []) or []:
                for content in getattr(item, "content", []) or []:
                    val = getattr(content, "text", None)
                    if val:
                        chunks.append(val)
            joined = "\n".join(chunks).strip()
            if joined:
                return joined
            LAST_REAL_AI_ERROR = f"{REAL_AI_PROVIDER} trả về rỗng"
            return None

        response = openai_client.chat.completions.create(
            model=REAL_AI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_tokens=700
        )
        text = response.choices[0].message.content.strip()
        if text:
            return text
        LAST_REAL_AI_ERROR = f"{REAL_AI_PROVIDER} trả về rỗng"
        return None
    except Exception as exc:
        LAST_REAL_AI_ERROR = str(exc)
        print("REAL AI ERROR:", exc)
        return None

def call_real_ai_assistant(message, user, db, intent, topic, recs, assess):
    status = real_ai_status()
    if not status.get("enabled"):
        return None
    prompt = f"""
Bạn là AI Mentor tiếng Việt trong nền tảng SkillPath AI.

Yêu cầu bắt buộc:
1. Trả lời ĐÚNG TRỌNG TÂM câu hỏi của người dùng ngay từ câu đầu tiên.
2. Nếu người dùng chỉ chào hỏi, hãy chào lại tự nhiên và hỏi mục tiêu học tập của họ.
3. Nếu người dùng hỏi "tư vấn học tập", hãy đưa ra lời khuyên cụ thể dựa trên hồ sơ, skill gap và top khóa học.
4. Trả lời bằng tiếng Việt, dễ hiểu, phù hợp sinh viên làm đồ án.
5. Chỉ tư vấn dựa trên hồ sơ người học và danh sách khóa học hệ thống cung cấp.
6. Không bịa tên khóa học ngoài danh sách.
7. Nếu thiếu dữ liệu, hãy nhắc cập nhật Hồ sơ AI hoặc làm Quiz đầu vào.
8. Trả lời ngắn gọn 3-6 câu hoặc tối đa 4 ý chính.

Hồ sơ người học:
{json.dumps(compact_user_context(user, assess), ensure_ascii=False)}

Ý định hệ thống đã nhận diện: {intent}
Chủ đề: {topic}

Top khóa học do Recommendation Engine nội bộ đã tính:
{json.dumps(compact_course_context(recs), ensure_ascii=False)}

Câu hỏi người dùng:
{message}

Hãy trả lời như một AI Mentor thật trong hệ thống gợi ý khóa học.
"""
    return openai_text_response(prompt, temperature=0.45)

def extract_json_object(text):
    if not text:
        return None
    raw = text.strip()
    raw = re.sub(r"^```(?:json)?", "", raw, flags=re.I).strip()
    raw = re.sub(r"```$", "", raw).strip()
    try:
        return json.loads(raw)
    except Exception:
        pass
    start = raw.find("{")
    end = raw.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(raw[start:end+1])
        except Exception:
            return None
    return None

def create_real_ai_plan(user, db):
    """Tạo My AI Plan bằng AI thật; nếu lỗi hoặc thiếu API key thì fallback sang kế hoạch nội bộ."""
    fallback = create_plan(user, db)
    status = real_ai_status()
    if not status.get("enabled"):
        fallback["provider"] = status
        fallback["realAiNote"] = "Đang dùng AI nội bộ vì chưa cấu hình AI thật."
        return fallback

    recs = recommendations(user, db["courses"], db["enrollments"], db)
    assess = assessment(user, db)
    prompt = f"""
Bạn là AI Mentor trong hệ thống SkillPath AI. Hãy tạo kế hoạch học cá nhân hóa 8 tuần.

Chỉ trả về JSON hợp lệ, không markdown, không giải thích ngoài JSON.
Schema bắt buộc:
{{
  "summary": "tóm tắt ngắn",
  "target": "mục tiêu",
  "readinessComment": "nhận xét mức sẵn sàng",
  "weeklyTasks": [
    {{
      "week": 1,
      "title": "Tuần 1: ...",
      "tasks": ["việc 1", "việc 2", "việc 3"],
      "expectedOutcome": "kết quả mong đợi"
    }}
  ],
  "mentorAdvice": ["lời khuyên 1", "lời khuyên 2", "lời khuyên 3"]
}}

Quy tắc:
1. weeklyTasks phải đủ đúng 8 tuần.
2. Ưu tiên dùng khóa học có trong danh sách recommendation.
3. Kế hoạch phải phù hợp số giờ học/tuần, trình độ và skill gap.
4. Viết tiếng Việt ngắn gọn, thực tế, dễ demo trong đồ án.

Hồ sơ người học:
{json.dumps(compact_user_context(user, assess), ensure_ascii=False)}

Skill gap:
{json.dumps(assess.get("skillGap", []), ensure_ascii=False)}

Khóa học phù hợp đã được hệ thống tính:
{json.dumps(compact_course_context(recs, limit=8), ensure_ascii=False)}
"""
    text = openai_text_response(prompt, temperature=0.35)
    data = extract_json_object(text)
    if not data or not isinstance(data.get("weeklyTasks"), list):
        fallback["provider"] = status
        fallback["realAiNote"] = "AI thật không trả về JSON hợp lệ nên hệ thống dùng kế hoạch nội bộ."
        return fallback

    weekly = data.get("weeklyTasks", [])[:8]
    while len(weekly) < 8:
        base = fallback["weeklyTasks"][len(weekly)]
        weekly.append(base)

    plan = dict(fallback)
    plan["id"] = "realplan" + str(int(time.time() * 1000))
    plan["provider"] = status
    plan["summary"] = data.get("summary", fallback.get("levelText", ""))
    plan["realAiNote"] = f"Kế hoạch này được tạo bằng AI thật ({REAL_AI_PROVIDER}) dựa trên Recommendation Engine nội bộ."
    plan["readinessComment"] = data.get("readinessComment", "")
    plan["mentorAdvice"] = data.get("mentorAdvice", [])[:5]
    plan["weeklyTasks"] = weekly
    plan["createdAt"] = now_iso()
    return plan

def ai_assistant(message, user, db):
    intent = detect_intent(message)
    topic = extract_topic(message, user)
    recs = recommendations(user, db["courses"], db["enrollments"], db)
    assess = assessment(user, db)
    gap = assess["skillGap"]
    path = learning_path(user, recs, gap)
    answer = ""
    cards = []
    actions = []
    payload = {}

    if intent == "greeting":
        answer = f"Chào bạn {user.get('name','')}. Mình sẵn sàng tư vấn lộ trình học cho bạn. Hiện mục tiêu của bạn là {user.get('careerTarget','chưa cập nhật')}; bạn có thể hỏi: 'tôi nên học gì trước', 'tạo lộ trình 8 tuần', hoặc 'phân tích skill gap'."
        cards = [
            {"type":"capability","title":"Tư vấn học tập cá nhân hóa","subtitle":"Dựa trên mục tiêu, trình độ và kỹ năng hiện tại","reason":"AI Mentor"},
            {"type":"capability","title":"Gợi ý khóa học phù hợp","subtitle":"Có AI Score và lý do gợi ý","reason":"Recommendation Engine"},
            {"type":"capability","title":"Tạo lộ trình học 8 tuần","subtitle":"Sắp xếp thứ tự học theo skill gap","reason":"My AI Plan"}
        ]
        actions = ["Tạo lộ trình 8 tuần", "Tạo quiz đầu vào"]
    elif intent == "learning_advice":
        top = recs[:3]
        missing = assess.get("weaknesses", [])[:5]
        strengths = assess.get("strengths", [])[:4]
        answer = f"Với mục tiêu {user.get('careerTarget','học tập cá nhân')}, bạn đang đạt mức sẵn sàng khoảng {assess['readiness']}%. Bạn nên học theo thứ tự: củng cố nền tảng, học kỹ năng còn thiếu, sau đó làm dự án thực tế. Kỹ năng nên bổ sung trước: {', '.join(missing) if missing else 'chưa phát hiện thiếu kỹ năng rõ ràng'}."
        if top:
            answer += f" Khóa nên bắt đầu là {top[0]['title']} vì {top[0]['ai'].get('explanation','phù hợp hồ sơ của bạn')}"
        cards = [{"type":"course","id":c["id"],"title":c["title"],"score":c["ai"]["score"],"subtitle":f"{c['level']} • {c['duration']} giờ","reason":c["ai"].get("explanation", ", ".join(c["ai"].get("reasons", [])))} for c in top]
        if strengths:
            cards.append({"type":"skill","title":"Kỹ năng đã có", "subtitle":", ".join(strengths), "reason":"Có thể tận dụng để học nhanh hơn"})
        actions = ["Lưu vào My AI Plan", "Tạo quiz đầu vào", "Tạo lộ trình 8 tuần"]
    elif intent == "recommend_course":
        top = recs[:5]
        answer = f"Mình đã phân tích hồ sơ và chọn {len(top)} khóa học phù hợp nhất với mục tiêu {user.get('careerTarget')}."
        cards = [{"type":"course","id":c["id"],"title":c["title"],"score":c["ai"]["score"],"subtitle":f"{c['level']} • {c['duration']} giờ","reason":", ".join(c["ai"]["reasons"])} for c in top]
        actions = ["Lưu vào My AI Plan", "AI đăng ký khóa đầu tiên", "Tạo quiz đầu vào"]
    elif intent == "create_roadmap":
        answer = f"Đây là lộ trình cá nhân hóa để đạt mục tiêu {user.get('careerTarget')}."
        cards = [{"type":"path","step":p["step"],"title":p["title"],"score":p["score"],"subtitle":f"{p['duration']} giờ • {p['level']}","reason":p["outcome"]} for p in path]
        actions = ["Lưu vào My AI Plan", "Đăng ký khóa đầu tiên"]
    elif intent == "skill_gap":
        answer = f"Mức sẵn sàng hiện tại là {assess['readiness']}%. AI đã phát hiện kỹ năng đã có và kỹ năng còn thiếu."
        cards = [{"type":"skill","title":g["skill"],"status":g["status"],"subtitle":"Đã có" if g["status"]=="done" else "Còn thiếu","reason":"Có trong hồ sơ" if g["status"]=="done" else "Nên bổ sung"} for g in gap]
        actions = ["Gợi ý khóa bù kỹ năng thiếu", "Tạo lộ trình 8 tuần"]
    elif intent == "generate_quiz":
        answer = f"Mình đã tạo quiz nhanh về {topic}."
        payload["quiz"] = [
            {"q": f"{topic} dùng để giải quyết vấn đề gì?", "options":["Xây dựng kỹ năng/dự án liên quan","Chỉ để trang trí","Không có ứng dụng","Chỉ dùng trong báo cáo"], "answer":0},
            {"q": f"Cách học {topic} hiệu quả nhất là gì?", "options":["Học lý thuyết kết hợp làm dự án nhỏ","Chỉ đọc tiêu đề","Bỏ qua thực hành","Học ngẫu nhiên"], "answer":0}
        ]
        cards = [{"type":"quiz","title":q["q"],"subtitle":" | ".join(q["options"]), "reason":q["options"][q["answer"]]} for q in payload["quiz"]]
    elif intent == "teacher_support":
        answer = "AI có thể hỗ trợ giảng viên tạo syllabus, outcomes, chương học, bài học và quiz."
        payload["syllabus"] = {"title": f"Khóa học {topic} theo dự án", "modules": ["Nền tảng", "Thực hành", "Dự án", "Đánh giá"]}
        cards = [{"type":"teacher","title":payload["syllabus"]["title"],"subtitle":" → ".join(payload["syllabus"]["modules"]), "reason":"Khung khóa học do AI tạo"}]
    elif intent in ["admin_support","generate_report"]:
        report = smart_admin_report(db)
        answer = report["summary"]
        payload["report"] = report
        cards = [{"type":"report","title":report["title"],"subtitle":report["generatedAt"],"reason":"AI phân tích dữ liệu hệ thống"}]
    elif intent == "explain_lesson":
        answer = f"{topic} là một nhóm kiến thức quan trọng. Bạn nên học khái niệm, xem ví dụ, làm bài thực hành và tự kiểm tra bằng quiz."
        cards = [{"type":"explain","title":f"Giải thích: {topic}","subtitle":"Khái niệm → Ví dụ → Thực hành","reason":"AI Tutor theo ngữ cảnh hồ sơ"}]
    elif intent == "technical_support":
        answer = "Hãy kiểm tra: đã cài Flask chưa, chạy python app.py chưa, mở đúng http://localhost:5000 chưa, và xem lỗi trong terminal."
        cards = [{"type":"tech","title":"Checklist debug Flask","subtitle":"pip install -r requirements.txt → python app.py → localhost:5000","reason":"Quy trình xử lý lỗi"}]
    else:
        answer = "Mình là AI Assistant trung tâm. Mình có thể tư vấn học tập, gợi ý khóa, tạo roadmap, phân tích skill gap, tạo quiz, hỗ trợ giảng viên và admin."
        cards = [
            {"type":"capability","title":"Tư vấn người học","subtitle":"Gợi ý khóa, roadmap, skill gap","reason":"Cá nhân hóa"},
            {"type":"capability","title":"Hỗ trợ giảng viên","subtitle":"Syllabus, quiz, outcomes","reason":"Teacher Copilot"},
            {"type":"capability","title":"Hỗ trợ admin","subtitle":"Thống kê, báo cáo, quản trị","reason":"Admin Copilot"}
        ]
    real_answer = call_real_ai_assistant(message, user, db, intent, topic, recs, assess)
    if real_answer:
        answer = real_answer
        payload["realAI"] = {**real_ai_status(), "used": True}
    else:
        status = real_ai_status()
        payload["realAI"] = {
            **status,
            "used": False,
            "message": "AI thật chưa trả lời được lần này, hệ thống đã dùng AI nội bộ để không bị gián đoạn.",
            "lastError": LAST_REAL_AI_ERROR
        }

    return {"intent": intent, "topic": topic, "answer": answer, "cards": cards, "actions": actions, "payload": payload}

def entry_quiz(user, topic):
    t = topic or user.get("major", "web")
    return [
        {"q": f"Bạn học {t} để làm gì?", "options":["Đi làm/làm dự án thực tế","Chỉ xem qua","Không có mục tiêu","Không chắc"], "answer":0},
        {"q": f"Cách học {t} hiệu quả nhất là gì?", "options":["Học lý thuyết kết hợp thực hành","Chỉ đọc tiêu đề","Bỏ qua bài tập","Không cần ôn tập"], "answer":0},
        {"q":"Khi gặp lỗi trong quá trình học, bạn nên làm gì?", "options":["Đọc lỗi, hỏi AI, thử sửa và ghi chú lại","Bỏ cuộc","Xóa dự án","Không cần tìm nguyên nhân"], "answer":0}
    ]

def evaluate_essay(question, answer, topic):
    text = normalize_text(answer)
    keywords = set(expand(tokenize(f"{topic} {question}")))
    hit = len([k for k in keywords if len(k)>2 and k in text])
    length_score = min(40, round(len(answer or "") / 4))
    keyword_score = min(40, hit * 8)
    clarity = 20 if re.search(r"vi du|ung dung|thuc te|du an", text) else 10
    score = max(10, min(100, length_score + keyword_score + clarity))
    feedback = []
    if score >= 80: feedback.append("Câu trả lời khá đầy đủ, có thể dùng để trình bày.")
    elif score >= 55: feedback.append("Câu trả lời đúng hướng nhưng cần bổ sung ví dụ và ý chính.")
    else: feedback.append("Câu trả lời còn ngắn, cần giải thích rõ khái niệm, vai trò và ví dụ.")
    if not re.search(r"vi du|ung dung|thuc te|du an", text): feedback.append("Nên thêm ví dụ thực tế hoặc bài tập minh họa.")
    if len(answer or "") < 80: feedback.append("Nên viết dài hơn, tối thiểu 3-5 câu.")
    return {"score": score, "feedback": feedback, "improvedAnswer": f"Có thể trả lời tốt hơn bằng cấu trúc: khái niệm của {topic}, vai trò trong dự án, ví dụ thực tế và kết luận ngắn gọn."}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/login", methods=["POST"])
def login():
    db = read_db()
    migrate_plain_passwords(db)
    db = read_db()
    body = request.get_json(force=True, silent=True) or {}
    user = next((u for u in db["users"] if u["email"] == body.get("email") and verify_password(u.get("password"), body.get("password"))), None)
    if not user:
        return jsonify({"message": "Sai email hoặc mật khẩu"}), 401
    if user.get("status") == "locked":
        return jsonify({"message": "Tài khoản đã bị khóa"}), 403
    token = secrets.token_hex(32)
    SESSIONS[token] = user["id"]
    add_event(db, "login", user["id"])
    add_audit(db, user, "login", "system")
    write_db(db)
    return jsonify({"token": token, "user": safe_user(user)})

@app.route("/api/register", methods=["POST"])
def register():
    db = read_db()
    body = request.get_json(force=True, silent=True) or {}
    if not body.get("name") or not body.get("email") or not body.get("password"):
        return jsonify({"message": "Vui lòng nhập đủ họ tên, email và mật khẩu"}), 400
    if any(u["email"] == body["email"] for u in db["users"]):
        return jsonify({"message": "Email đã tồn tại"}), 409
    role = body.get("role") if body.get("role") in ["student","teacher"] else "student"
    user = {
        "id": "u" + str(int(time.time()*1000)),
        "name": body["name"], "email": body["email"], "password": hash_password(body["password"]), "role": role, "status":"active",
        "major": body.get("major","web"), "level": body.get("level","beginner"),
        "skills": body.get("skills", []), "interests": body.get("interests", []),
        "goal": body.get("goal",""), "careerTarget": body.get("careerTarget","Web Fullstack Developer"),
        "hoursPerWeek": int(body.get("hoursPerWeek", 8)), "learningStyle": body.get("learningStyle","project"),
        "onboardingCompleted": False
    }
    db["users"].append(user)
    add_event(db, "register", user["id"])
    add_audit(db, user, "register", "account")
    write_db(db)
    return jsonify({"user": safe_user(user)}), 201

@app.route("/api/profile", methods=["PUT"])
def update_profile():
    user, err = require_permission("profile:update")
    if err: return err
    db = read_db()
    body = request.get_json(force=True, silent=True) or {}
    target = next(u for u in db["users"] if u["id"] == user["id"])
    for k in ["name","major","level","goal","careerTarget","learningStyle"]:
        if k in body: target[k] = body[k]
    if "hoursPerWeek" in body: target["hoursPerWeek"] = int(body.get("hoursPerWeek") or 0)
    if isinstance(body.get("skills"), list): target["skills"] = body["skills"]
    if isinstance(body.get("interests"), list): target["interests"] = body["interests"]
    add_event(db, "profile_update", user["id"])
    write_db(db)
    return jsonify({"user": safe_user(target)})

@app.route("/api/onboarding", methods=["POST"])
def onboarding():
    user, err = require_permission("profile:update")
    if err: return err
    db = read_db()
    body = request.get_json(force=True, silent=True) or {}
    target = next(u for u in db["users"] if u["id"] == user["id"])
    for k in ["careerTarget","major","level","goal","learningStyle"]:
        if k in body: target[k] = body[k]
    if "hoursPerWeek" in body: target["hoursPerWeek"] = int(body.get("hoursPerWeek") or 8)
    if isinstance(body.get("skills"), list): target["skills"] = body["skills"]
    if isinstance(body.get("interests"), list): target["interests"] = body["interests"]
    target["onboardingCompleted"] = True
    plan = create_plan(target, db)
    db["aiPlans"] = [p for p in db.get("aiPlans", []) if p["userId"] != target["id"]]
    db["aiPlans"].append(plan)
    add_event(db, "ai_onboarding_completed", target["id"])
    write_db(db)
    return jsonify({"message":"AI Onboarding hoàn tất", "user": safe_user(target), "plan": plan})

@app.route("/api/courses", methods=["GET"])
def courses():
    user, err = require_permission("course:view")
    if err: return err
    db = read_db()
    q = normalize_text(request.args.get("q", ""))
    category = request.args.get("category", "all")
    level = request.args.get("level", "all")
    rows = db["courses"]
    if category != "all": rows = [c for c in rows if c["category"] == category]
    if level != "all": rows = [c for c in rows if c["level"] == level]
    if q:
        rows = [c for c in rows if q in normalize_text(course_doc(c)) or any(t in normalize_text(course_doc(c)) for t in tokenize(q))]
    return jsonify({"courses": rows})

@app.route("/api/courses/<course_id>", methods=["GET"])
def course_detail(course_id):
    user, err = require_permission("course:view")
    if err: return err
    db = read_db()
    c = next((x for x in db["courses"] if x["id"] == course_id), None)
    if not c: return jsonify({"message":"Không tìm thấy khóa học"}), 404
    return jsonify({"course": c})

@app.route("/api/courses", methods=["POST"])
def create_course():
    user, err = require_permission("course:create")
    if err: return err
    db = read_db()
    body = request.get_json(force=True, silent=True) or {}
    course = {
        "id": "c" + str(int(time.time()*1000)),
        "title": body.get("title","Khóa học mới"), "category": body.get("category","web"), "level": body.get("level","beginner"),
        "teacherId": user["id"], "teacherName": user["name"], "duration": int(body.get("duration",30)), "price": int(body.get("price",0)),
        "rating": 4.5, "students": 0, "status": "approved" if user["role"] == "admin" else "pending",
        "image": "https://images.unsplash.com/photo-1522202176988-66273c2fd55f?w=1200",
        "description": body.get("description",""), "tags": body.get("tags", []), "outcomes": body.get("outcomes", []),
        "modules": [], "quiz": [], "reviews": []
    }
    db["courses"].append(course)
    add_event(db, "course_created", user["id"])
    write_db(db)
    return jsonify({"course": course}), 201

@app.route("/api/ai/provider-status")
def api_ai_provider_status():
    user, err = require_permission("ai:chat")
    if err: return err
    return jsonify({"status": real_ai_status()})


@app.route("/api/real-ai/status")
def api_real_ai_status_public():
    """Endpoint kiểm tra AI thật, không cần đăng nhập.
    Dùng để test nhanh trên trình duyệt: /api/real-ai/status
    """
    return jsonify(real_ai_status())

@app.route("/api/ai/assistant", methods=["POST"])
def ai_chat():
    user, err = require_permission("ai:chat")
    if err: return err
    db = read_db()
    body = request.get_json(force=True, silent=True) or {}
    result = ai_assistant(body.get("message",""), user, db)
    if result["intent"] == "teacher_support" and not has_permission(user, "teacher:ai"):
        return jsonify({"message":"Chỉ Giảng viên hoặc Admin được dùng AI giảng viên"}), 403
    if result["intent"] in ["admin_support","generate_report"] and not has_permission(user, "report:view"):
        return jsonify({"message":"Chỉ Admin được dùng AI báo cáo/quản trị"}), 403
    db.setdefault("aiConversations", []).append({"id":"ai"+str(int(time.time()*1000)), "userId":user["id"], "message":body.get("message",""), "result":{"intent":result["intent"],"topic":result["topic"]}, "time":now_iso()})
    add_event(db, "ai_assistant", user["id"])
    write_db(db)
    return jsonify(result)

@app.route("/api/ai/assessment")
def api_assessment():
    user, err = require_permission("ai:chat")
    if err: return err
    db = read_db()
    return jsonify({"assessment": assessment(user, db)})

@app.route("/api/ai/recommendations")
def api_recommendations():
    user, err = require_permission("ai:chat")
    if err: return err
    db = read_db()
    recs = recommendations(user, db["courses"], db["enrollments"], db)
    gap = skill_gap(user, db)
    history = log_recommendation_history(db, user, recs, "recommendation_page")
    add_event(db, "ai_recommendations_viewed", user["id"])
    write_db(db)
    return jsonify({"recommendations": recs, "skillGap": gap, "learningPath": learning_path(user, recs, gap), "assessment": assessment(user, db), "mentor": ai_mentor_tip(user, db), "history": history})

@app.route("/api/ai/analysis")
def api_learning_analysis():
    user, err = require_permission("ai:chat")
    if err: return err
    db = read_db()
    analysis = learning_analysis(user, db)
    log_recommendation_history(db, user, analysis["recommendations"], "learning_analysis")
    add_event(db, "ai_learning_analysis", user["id"])
    write_db(db)
    return jsonify({"analysis": analysis})

@app.route("/api/ai/recommendation-history")
def api_my_recommendation_history():
    user, err = require_permission("ai:chat")
    if err: return err
    db = read_db()
    rows = [h for h in db.get("recommendationHistory", []) if h.get("userId") == user["id"]]
    return jsonify({"history": list(reversed(rows[-30:]))})

@app.route("/api/ai/entry-quiz", methods=["GET", "POST"])
def api_entry_quiz_v2():
    user, err = require_permission("ai:action")
    if err: return err
    db = read_db()
    if request.method == "GET":
        topic = request.args.get("topic") or user.get("major", "web")
        quiz = {"id":"quiz"+str(int(time.time()*1000)), "userId":user["id"], "topic":topic, "quiz":entry_quiz(user, topic), "createdAt":now_iso(), "status":"created"}
        db.setdefault("entryQuizzes", []).append(quiz)
        add_event(db, "ai_entry_quiz_created", user["id"])
        write_db(db)
        return jsonify({"quiz": quiz})
    body = request.get_json(force=True, silent=True) or {}
    quiz_id = body.get("quizId")
    answers = body.get("answers", [])
    quiz = next((q for q in reversed(db.get("entryQuizzes", [])) if q.get("id") == quiz_id and q.get("userId") == user["id"]), None)
    if not quiz:
        return jsonify({"message":"Không tìm thấy quiz đầu vào"}), 404
    total = max(1, len(quiz.get("quiz", [])))
    correct = 0
    for i, q in enumerate(quiz.get("quiz", [])):
        if i < len(answers) and int(answers[i]) == int(q.get("answer", 0)):
            correct += 1
    score = round(correct / total * 100)
    inferred_level = "advanced" if score >= 80 else "intermediate" if score >= 50 else "beginner"
    target = next(u for u in db["users"] if u["id"] == user["id"])
    target["level"] = inferred_level
    topic_tokens = [t for t in tokenize(quiz.get("topic", "")) if len(t) > 1]
    if score >= 70:
        target.setdefault("skills", [])
        for t in topic_tokens:
            if t not in target["skills"]:
                target["skills"].append(t)
    quiz["status"] = "submitted"
    quiz["answers"] = answers
    quiz["score"] = score
    quiz["inferredLevel"] = inferred_level
    quiz["submittedAt"] = now_iso()
    plan = create_plan(target, db)
    db["aiPlans"] = [p for p in db.get("aiPlans", []) if p["userId"] != target["id"]]
    db["aiPlans"].append(plan)
    add_event(db, "ai_entry_quiz_submitted", user["id"])
    write_db(db)
    return jsonify({"quiz": quiz, "score": score, "inferredLevel": inferred_level, "user": safe_user(target), "plan": plan})

@app.route("/api/ai/plan", methods=["GET","POST"])
def ai_plan():
    user, err = require_permission("myplan:view")
    if err: return err
    db = read_db()
    if request.method == "POST":
        body = request.get_json(force=True, silent=True) or {}
        plan = create_real_ai_plan(user, db) if body.get("useRealAI") else create_plan(user, db)
        db["aiPlans"] = [p for p in db.get("aiPlans", []) if p["userId"] != user["id"]]
        db["aiPlans"].append(plan)
        add_event(db, "real_ai_plan_saved" if body.get("useRealAI") else "ai_plan_saved", user["id"])
        write_db(db)
        return jsonify({"plan": plan, "provider": plan.get("provider", real_ai_status())}), 201
    plan = next((p for p in reversed(db.get("aiPlans", [])) if p["userId"] == user["id"]), None)
    return jsonify({"plan": plan})

@app.route("/api/ai/action", methods=["POST"])
def ai_action():
    user, err = require_permission("ai:action")
    if err: return err
    db = read_db()
    body = request.get_json(force=True, silent=True) or {}
    action = body.get("action")
    if action == "real_ai_plan":
        plan = create_real_ai_plan(user, db)
        db["aiPlans"] = [p for p in db.get("aiPlans", []) if p["userId"] != user["id"]]
        db["aiPlans"].append(plan)
        add_event(db, "real_ai_plan_saved", user["id"])
        write_db(db)
        return jsonify({"message":"Đã tạo My AI Plan bằng AI thật" if plan.get("provider",{}).get("enabled") else "Đã tạo My AI Plan bằng AI nội bộ do chưa cấu hình API key", "plan":plan})
    if action == "save_plan":
        plan = create_plan(user, db)
        db["aiPlans"] = [p for p in db.get("aiPlans", []) if p["userId"] != user["id"]]
        db["aiPlans"].append(plan)
        add_event(db, "ai_plan_saved", user["id"])
        write_db(db)
        return jsonify({"message":"Đã lưu My AI Plan", "plan":plan})
    if action == "enroll_first":
        if not has_permission(user, "course:enroll"):
            return jsonify({"message":"Tài khoản này không được đăng ký khóa học"}), 403
        recs = recommendations(user, db["courses"], db["enrollments"], db)
        first = next((c for c in recs if not any(e["userId"]==user["id"] and e["courseId"]==c["id"] for e in db["enrollments"])), None)
        if not first: return jsonify({"message":"Không tìm thấy khóa phù hợp"}), 404
        enrollment = {"id":"e"+str(int(time.time()*1000)), "userId":user["id"], "courseId":first["id"], "progress":0, "status":"learning", "completedLessons":[], "quizScore":0}
        db["enrollments"].append(enrollment)
        for c in db["courses"]:
            if c["id"] == first["id"]: c["students"] = c.get("students",0) + 1
        add_event(db, "ai_enroll_first", user["id"])
        write_db(db)
        return jsonify({"message":"AI đã đăng ký khóa học đầu tiên", "course":first, "enrollment":enrollment})
    if action == "entry_quiz":
        quiz = {"id":"quiz"+str(int(time.time()*1000)), "userId":user["id"], "topic":body.get("topic", user.get("major","web")), "quiz":entry_quiz(user, body.get("topic")), "createdAt":now_iso()}
        db.setdefault("entryQuizzes", []).append(quiz)
        add_event(db, "ai_entry_quiz", user["id"])
        write_db(db)
        return jsonify({"message":"AI đã tạo quiz đầu vào", "quiz":quiz})
    if action == "evaluate_essay":
        ev = {"id":"essay"+str(int(time.time()*1000)), "userId":user["id"], "question":body.get("question",""), "answer":body.get("answer",""), "topic":body.get("topic", user.get("major","web")), "evaluation": evaluate_essay(body.get("question",""), body.get("answer",""), body.get("topic", user.get("major","web"))), "createdAt":now_iso()}
        db.setdefault("essayEvaluations", []).append(ev)
        add_event(db, "ai_essay_evaluation", user["id"])
        write_db(db)
        return jsonify({"message":"AI đã chấm câu trả lời tự luận", "evaluation":ev})
    if action == "admin_report":
        if not has_permission(user, "report:view"):
            return jsonify({"message":"Chỉ Admin"}), 403
        return jsonify({"message":"Đã tạo báo cáo Admin", "report":smart_admin_report(db)})
    return jsonify({"message":"Action không hợp lệ"}), 400

@app.route("/api/enrollments", methods=["GET","POST"])
def enrollments():
    db = read_db()
    if request.method == "GET":
        user, err = require_permission("learning:view")
        if err: return err
        rows = [e for e in db["enrollments"] if user["role"] == "admin" or e["userId"] == user["id"]]
        data = []
        for e in rows:
            item = dict(e)
            item["course"] = next((c for c in db["courses"] if c["id"] == e["courseId"]), None)
            data.append(item)
        return jsonify({"enrollments": data})
    user, err = require_permission("course:enroll")
    if err: return err
    body = request.get_json(force=True, silent=True) or {}
    course = next((c for c in db["courses"] if c["id"] == body.get("courseId")), None)
    if not course: return jsonify({"message":"Không tìm thấy khóa học"}), 404
    if any(e["userId"] == user["id"] and e["courseId"] == course["id"] for e in db["enrollments"]):
        return jsonify({"message":"Bạn đã đăng ký khóa học này"}), 409
    e = {"id":"e"+str(int(time.time()*1000)), "userId":user["id"], "courseId":course["id"], "progress":0, "status":"learning", "completedLessons":[], "quizScore":0}
    db["enrollments"].append(e)
    course["students"] = course.get("students", 0) + 1
    add_event(db, "enrollment", user["id"])
    write_db(db)
    return jsonify({"enrollment": e}), 201

@app.route("/api/teacher/courses", methods=["GET"])
def teacher_courses():
    user, err = require_permission("teacher:studio")
    if err: return err
    db = read_db()
    rows = [c for c in db["courses"] if user["role"] == "admin" or c.get("teacherId") == user["id"] or c.get("teacherName") == user["name"]]
    data = []
    for c in rows:
        item = dict(c)
        item["stats"] = course_completion_stats(db, c["id"])
        data.append(item)
    return jsonify({"courses": data})

@app.route("/api/teacher/courses/<course_id>", methods=["PUT"])
def teacher_update_course(course_id):
    user, err = require_permission("teacher:studio")
    if err: return err
    db = read_db()
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    if not course: return jsonify({"message":"Không tìm thấy khóa học"}), 404
    if user["role"] != "admin" and course.get("teacherId") != user["id"] and course.get("teacherName") != user["name"]:
        return jsonify({"message":"Chỉ được sửa khóa học của chính giảng viên"}), 403
    body = request.get_json(force=True, silent=True) or {}
    for k in ["title","category","level","description","image"]:
        if k in body: course[k] = body[k]
    if "duration" in body: course["duration"] = int(body.get("duration") or 0)
    if "price" in body: course["price"] = int(body.get("price") or 0)
    if isinstance(body.get("tags"), list): course["tags"] = body["tags"]
    if isinstance(body.get("outcomes"), list): course["outcomes"] = body["outcomes"]
    course["status"] = "approved" if user["role"] == "admin" else "pending"
    add_event(db, "teacher_course_updated", user["id"])
    write_db(db)
    return jsonify({"course": course})

@app.route("/api/teacher/courses/<course_id>/module", methods=["POST"])
def teacher_add_module(course_id):
    user, err = require_permission("teacher:studio")
    if err: return err
    db = read_db()
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    if not course: return jsonify({"message":"Không tìm thấy khóa học"}), 404
    body = request.get_json(force=True, silent=True) or {}
    course.setdefault("modules", []).append({"title": body.get("title","Chương mới"), "lessons": body.get("lessons", [])})
    course["status"] = "approved" if user["role"] == "admin" else "pending"
    add_event(db, "teacher_module_added", user["id"])
    write_db(db)
    return jsonify({"course": course}), 201

@app.route("/api/teacher/courses/<course_id>/quiz", methods=["POST"])
def teacher_add_quiz(course_id):
    user, err = require_permission("teacher:studio")
    if err: return err
    db = read_db()
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    if not course: return jsonify({"message":"Không tìm thấy khóa học"}), 404
    body = request.get_json(force=True, silent=True) or {}
    course.setdefault("quiz", []).append({"q": body.get("q","Câu hỏi mới"), "options": body.get("options", ["A","B","C","D"]), "answer": int(body.get("answer",0))})
    course["status"] = "approved" if user["role"] == "admin" else "pending"
    add_event(db, "teacher_quiz_added", user["id"])
    write_db(db)
    return jsonify({"course": course}), 201

@app.route("/api/teacher/courses/<course_id>/students")
def teacher_course_students(course_id):
    user, err = require_permission("teacher:studio")
    if err: return err
    db = read_db()
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    if not course: return jsonify({"message":"Không tìm thấy khóa học"}), 404
    rows = []
    for e in db["enrollments"]:
        if e["courseId"] == course_id:
            item = dict(e)
            item["user"] = safe_user(next((u for u in db["users"] if u["id"] == e["userId"]), None))
            rows.append(item)
    return jsonify({"students": rows, "stats": course_completion_stats(db, course_id)})

@app.route("/api/admin/users")
def admin_users():
    user, err = require_permission("user:view")
    if err: return err
    db = read_db()
    return jsonify({"users": [safe_user(u) for u in db["users"]]})

@app.route("/api/admin/users/<user_id>", methods=["PUT"])
def admin_update_user(user_id):
    user, err = require_permission("user:manage")
    if err: return err
    db = read_db()
    target = next((u for u in db["users"] if u["id"] == user_id), None)
    if not target: return jsonify({"message":"Không tìm thấy người dùng"}), 404
    body = request.get_json(force=True, silent=True) or {}
    if body.get("status") in ["active","locked"]: target["status"] = body["status"]
    if body.get("role") in ["student","teacher","admin"]: target["role"] = body["role"]
    add_event(db, "admin_user_updated", user["id"])
    write_db(db)
    return jsonify({"user": safe_user(target)})

@app.route("/api/admin/courses")
def admin_courses():
    user, err = require_permission("admin:control")
    if err: return err
    db = read_db()
    rows = []
    for c in db["courses"]:
        item = dict(c)
        item["stats"] = course_completion_stats(db, c["id"])
        rows.append(item)
    return jsonify({"courses": rows})

@app.route("/api/admin/courses/<course_id>", methods=["PUT","DELETE"])
def admin_course_action(course_id):
    user, err = require_permission("admin:control")
    if err: return err
    db = read_db()
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    if not course: return jsonify({"message":"Không tìm thấy khóa học"}), 404
    if request.method == "DELETE":
        db["courses"] = [c for c in db["courses"] if c["id"] != course_id]
        db["enrollments"] = [e for e in db["enrollments"] if e["courseId"] != course_id]
        add_event(db, "admin_course_deleted", user["id"])
        write_db(db)
        return jsonify({"message":"Đã xóa khóa học"})
    body = request.get_json(force=True, silent=True) or {}
    if body.get("status") in ["approved","pending","rejected"]:
        course["status"] = body["status"]
    add_event(db, "admin_course_updated", user["id"])
    write_db(db)
    return jsonify({"course": course})

@app.route("/api/admin/report")
def admin_report():
    user, err = require_permission("report:view")
    if err: return err
    db = read_db()
    return jsonify({"report": smart_admin_report(db)})

@app.route("/api/stats")
def api_stats():
    user, err = require_permission("system:stats")
    if err: return err
    db = read_db()
    return jsonify({"stats": stats(db)})

@app.route("/api/learning/<course_id>/complete", methods=["POST"])
def complete_lesson(course_id):
    user, err = require_permission("learning:view")
    if err: return err
    db = read_db()
    body = request.get_json(force=True, silent=True) or {}
    lesson = body.get("lesson")
    enrollment = next((e for e in db["enrollments"] if e["userId"] == user["id"] and e["courseId"] == course_id), None)
    if not enrollment:
        return jsonify({"message":"Bạn chưa đăng ký khóa học này"}), 404
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    if not course:
        return jsonify({"message":"Không tìm thấy khóa học"}), 404
    lessons = []
    for m in course.get("modules", []):
        lessons.extend(m.get("lessons", []))
    if lesson and lesson not in enrollment.setdefault("completedLessons", []):
        enrollment["completedLessons"].append(lesson)
    total = max(1, len(lessons))
    enrollment["progress"] = min(100, round(len(enrollment.get("completedLessons", [])) / total * 100))
    if enrollment["progress"] >= 100:
        enrollment["status"] = "completed"
        enrollment["completedAt"] = enrollment.get("completedAt") or datetime.now().strftime("%d/%m/%Y")
    add_event(db, "lesson_completed", user["id"])
    write_db(db)
    return jsonify({"message":"Đã hoàn thành bài học", "enrollment": enrollment, "course": course})


@app.route("/api/learning/<course_id>/quiz", methods=["POST"])
def submit_course_quiz(course_id):
    user, err = require_permission("learning:view")
    if err: return err
    db = read_db()
    body = request.get_json(force=True, silent=True) or {}
    answers = body.get("answers", [])
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    enrollment = next((e for e in db["enrollments"] if e["userId"] == user["id"] and e["courseId"] == course_id), None)
    if not course or not enrollment:
        return jsonify({"message":"Không tìm thấy khóa học hoặc đăng ký"}), 404
    quiz = course.get("quiz", [])
    correct = 0
    for i, q in enumerate(quiz):
        if i < len(answers) and int(answers[i]) == int(q.get("answer", 0)):
            correct += 1
    score = round(correct / max(1, len(quiz)) * 100)
    enrollment["quizScore"] = score
    if score >= 80 and enrollment.get("progress", 0) >= 80:
        enrollment["progress"] = 100
        enrollment["status"] = "completed"
        enrollment["completedAt"] = enrollment.get("completedAt") or datetime.now().strftime("%d/%m/%Y")
    add_event(db, "quiz_submitted", user["id"])
    write_db(db)
    return jsonify({"message":"Đã nộp quiz", "score": score, "correct": correct, "total": len(quiz), "enrollment": enrollment})


def certificate_code(user_id, course_id):
    return f"CERT-SKILLPATH-{str(user_id).upper()}-{str(course_id).upper()}"

def certificate_payload(user, course, enrollment):
    code = certificate_code(user["id"], course["id"])
    issued = enrollment.get("completedAt") or datetime.now().strftime("%d/%m/%Y")
    return {
        "certificateId": code,
        "studentName": user["name"],
        "courseTitle": course["title"],
        "courseId": course["id"],
        "userId": user["id"],
        "issuedAt": issued,
        "teacherName": course.get("teacherName", "SkillPath AI"),
        "score": enrollment.get("quizScore", 0),
        "verifyUrl": f"/verify/{code}"
    }

@app.route("/api/certificate/<course_id>")
def certificate(course_id):
    user, err = require_permission("learning:view")
    if err: return err
    db = read_db()
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    enrollment = next((e for e in db["enrollments"] if e["userId"] == user["id"] and e["courseId"] == course_id), None)
    if not course or not enrollment:
        return jsonify({"message":"Không tìm thấy dữ liệu chứng chỉ"}), 404
    if enrollment.get("progress", 0) < 100:
        return jsonify({"message":"Bạn cần hoàn thành 100% khóa học để nhận chứng chỉ"}), 403
    if not enrollment.get("completedAt"):
        enrollment["completedAt"] = datetime.now().strftime("%d/%m/%Y")
        write_db(db)
    return jsonify({"certificate": certificate_payload(user, course, enrollment)})

@app.route("/api/certificates/verify/<cert_id>")
def verify_certificate_api(cert_id):
    db = read_db()
    for e in db.get("enrollments", []):
        if e.get("progress", 0) < 100:
            continue
        if certificate_code(e.get("userId"), e.get("courseId")) == cert_id:
            u = next((x for x in db.get("users", []) if x["id"] == e.get("userId")), None)
            c = next((x for x in db.get("courses", []) if x["id"] == e.get("courseId")), None)
            if u and c:
                return jsonify({"valid": True, "certificate": certificate_payload(u, c, e)})
    return jsonify({"valid": False, "message":"Không tìm thấy hoặc chứng chỉ chưa hợp lệ"}), 404

@app.route("/verify/<cert_id>")
def verify_certificate_page(cert_id):
    db = read_db()
    cert = None
    for e in db.get("enrollments", []):
        if e.get("progress", 0) < 100:
            continue
        if certificate_code(e.get("userId"), e.get("courseId")) == cert_id:
            u = next((x for x in db.get("users", []) if x["id"] == e.get("userId")), None)
            c = next((x for x in db.get("courses", []) if x["id"] == e.get("courseId")), None)
            if u and c:
                cert = certificate_payload(u, c, e)
                break
    valid_html = f"""
    <h1>Chứng chỉ hợp lệ</h1>
    <p><b>Học viên:</b> {cert['studentName']}</p>
    <p><b>Khóa học:</b> {cert['courseTitle']}</p>
    <p><b>Giảng viên:</b> {cert['teacherName']}</p>
    <p><b>Ngày cấp:</b> {cert['issuedAt']}</p>
    <p><b>Điểm quiz:</b> {cert['score']}/100</p>
    <p class='code'>{cert['certificateId']}</p>
    """ if cert else f"<h1>Chứng chỉ không hợp lệ</h1><p>Không tìm thấy mã: {cert_id}</p>"
    return f"""
    <!DOCTYPE html><html lang='vi'><head><meta charset='UTF-8'><title>Xác thực chứng chỉ</title>
    <style>body{{font-family:Arial,sans-serif;background:#f8fafc;color:#0f172a;padding:40px}}.box{{max-width:720px;margin:auto;background:#fff;border-radius:24px;padding:40px;box-shadow:0 20px 70px rgba(15,23,42,.12);border:1px solid #e5e7eb}}h1{{color:#2563eb}}.code{{background:#eff6ff;border:1px dashed #2563eb;padding:16px;border-radius:14px;font-weight:700;word-break:break-all}}</style></head>
    <body><div class='box'>{valid_html}</div></body></html>
    """

@app.route("/certificate/<course_id>/print")
def certificate_print(course_id):
    user, err = require_permission("learning:view")
    if err: return err
    db = read_db()
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    enrollment = next((e for e in db["enrollments"] if e["userId"] == user["id"] and e["courseId"] == course_id), None)
    if not course or not enrollment or enrollment.get("progress", 0) < 100:
        return "Chưa đủ điều kiện cấp chứng chỉ", 403
    if not enrollment.get("completedAt"):
        enrollment["completedAt"] = datetime.now().strftime("%d/%m/%Y")
        write_db(db)
    cert = certificate_payload(user, course, enrollment)
    verify_url = cert["verifyUrl"]
    html = f"""
    <!DOCTYPE html>
    <html lang='vi'>
    <head>
      <meta charset='UTF-8'>
      <title>Chứng chỉ {course['title']}</title>
      <style>
        body{{font-family:Arial,sans-serif;background:#f8fafc;padding:40px;color:#0f172a}}
        .cert{{max-width:980px;margin:auto;background:white;border:12px solid #2563eb;border-radius:24px;padding:56px;text-align:center;box-shadow:0 20px 60px rgba(0,0,0,.12)}}
        h1{{font-size:50px;color:#1d4ed8;margin:0}} h2{{font-size:32px;margin:18px 0;color:#111827}}
        p{{font-size:20px;line-height:1.7}} .id{{margin-top:24px;color:#334155;font-weight:700;word-break:break-all}}
        .verify{{display:flex;gap:18px;justify-content:center;align-items:center;margin-top:24px;flex-wrap:wrap}}.qr{{width:112px;height:112px;border:3px solid #1d4ed8;border-radius:16px;display:grid;place-items:center;font-weight:800;color:#1d4ed8;background:repeating-linear-gradient(45deg,#eff6ff,#eff6ff 6px,#dbeafe 6px,#dbeafe 12px)}}
        button{{padding:12px 18px;border:0;background:#2563eb;color:white;border-radius:10px;font-weight:bold}}
        @media print{{button{{display:none}} body{{background:white}} .cert{{box-shadow:none}}}}
      </style>
    </head>
    <body>
      <div class='cert'>
        <h1>CHỨNG CHỈ HOÀN THÀNH</h1>
        <p>Chứng nhận học viên</p>
        <h2>{user['name']}</h2>
        <p>đã hoàn thành khóa học</p>
        <h2>{course['title']}</h2>
        <p>Giảng viên: {course.get('teacherName','SkillPath AI')}<br>Ngày cấp: {cert['issuedAt']}<br>Điểm quiz: {enrollment.get('quizScore',0)}/100</p>
        <div class='verify'><div class='qr'>VERIFY</div><div><p class='id'>Mã chứng chỉ: {cert['certificateId']}</p><p>Link xác thực: {verify_url}</p></div></div>
        <button onclick='window.print()'>In chứng chỉ</button>
      </div>
    </body>
    </html>
    """
    return html

@app.route("/api/admin/export/users.csv")
def export_users_csv():
    user, err = require_permission("report:view")
    if err: return err
    db = read_db()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id","name","email","role","status","careerTarget","level"])
    for u in db["users"]:
        writer.writerow([u.get("id"),u.get("name"),u.get("email"),u.get("role"),u.get("status"),u.get("careerTarget"),u.get("level")])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition":"attachment; filename=skillpath_users.csv"})


@app.route("/api/admin/export/courses.csv")
def export_courses_csv():
    user, err = require_permission("report:view")
    if err: return err
    db = read_db()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id","title","category","level","teacher","students","rating","status"])
    for c in db["courses"]:
        writer.writerow([c.get("id"),c.get("title"),c.get("category"),c.get("level"),c.get("teacherName"),c.get("students"),c.get("rating"),c.get("status")])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition":"attachment; filename=skillpath_courses.csv"})


@app.route("/api/course/<course_id>/related")
def related_courses(course_id):
    user, err = require_permission("course:view")
    if err: return err
    db = read_db()
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    if not course:
        return jsonify({"message":"Không tìm thấy khóa học"}), 404
    fake_user = dict(user)
    fake_user["major"] = course.get("category", user.get("major"))
    fake_user["skills"] = course.get("tags", [])
    fake_user["interests"] = course.get("tags", [])
    recs = [c for c in recommendations(fake_user, db["courses"], db["enrollments"], db) if c["id"] != course_id][:4]
    return jsonify({"related": recs})


@app.route("/api/dashboard")
def role_dashboard():
    user = get_current_user()
    if not user:
        return jsonify({"message": "Chưa đăng nhập"}), 401
    db = read_db()
    if user["role"] == "student":
        return jsonify({"role": "student", "dashboard": student_dashboard_data(user, db)})
    if user["role"] == "teacher":
        return jsonify({"role": "teacher", "dashboard": teacher_dashboard_data(user, db)})
    return jsonify({"role": "admin", "dashboard": admin_dashboard_data(user, db)})


@app.route("/api/notifications", methods=["GET", "POST"])
def notifications():
    user = get_current_user()
    if not user:
        return jsonify({"message":"Chưa đăng nhập"}), 401
    db = read_db()
    if request.method == "POST":
        body = request.get_json(force=True, silent=True) or {}
        if user["role"] != "admin":
            return jsonify({"message":"Chỉ Admin được tạo thông báo"}), 403
        target_user = body.get("userId")
        note = {
            "id": "n" + str(int(time.time()*1000)),
            "userId": target_user,
            "title": body.get("title", "Thông báo hệ thống"),
            "message": body.get("message", ""),
            "type": body.get("type", "system"),
            "read": False,
            "createdAt": now_iso()
        }
        db.setdefault("notifications", []).append(note)
        add_audit(db, user, "notification_created", target_user or "all")
        write_db(db)
        return jsonify({"notification": note}), 201
    notes = [n for n in db.get("notifications", []) if n.get("userId") == user["id"]]
    return jsonify({"notifications": list(reversed(notes))})


@app.route("/api/notifications/<note_id>/read", methods=["PUT"])
def mark_notification_read(note_id):
    user = get_current_user()
    if not user:
        return jsonify({"message":"Chưa đăng nhập"}), 401
    db = read_db()
    note = next((n for n in db.get("notifications", []) if n["id"] == note_id and n.get("userId") == user["id"]), None)
    if not note:
        return jsonify({"message":"Không tìm thấy thông báo"}), 404
    note["read"] = True
    write_db(db)
    return jsonify({"notification": note})


@app.route("/api/learning/<course_id>/notes", methods=["GET", "POST"])
def learning_notes(course_id):
    user, err = require_permission("learning:view")
    if err: return err
    db = read_db()
    if request.method == "POST":
        body = request.get_json(force=True, silent=True) or {}
        note = {
            "id": "note" + str(int(time.time()*1000)),
            "userId": user["id"],
            "courseId": course_id,
            "lesson": body.get("lesson", ""),
            "content": body.get("content", ""),
            "createdAt": now_iso()
        }
        db.setdefault("learningNotes", []).append(note)
        add_audit(db, user, "learning_note_created", course_id)
        write_db(db)
        return jsonify({"note": note}), 201
    notes = [n for n in db.get("learningNotes", []) if n.get("userId") == user["id"] and n.get("courseId") == course_id]
    return jsonify({"notes": list(reversed(notes))})


@app.route("/api/courses/<course_id>/review", methods=["POST"])
def add_course_review(course_id):
    user, err = require_permission("course:view")
    if err: return err
    db = read_db()
    course = next((c for c in db["courses"] if c["id"] == course_id), None)
    if not course:
        return jsonify({"message":"Không tìm thấy khóa học"}), 404
    body = request.get_json(force=True, silent=True) or {}
    rating = max(1, min(5, int(body.get("rating", 5))))
    review = {
        "userId": user["id"],
        "userName": user["name"],
        "rating": rating,
        "comment": body.get("comment", ""),
        "createdAt": now_iso()
    }
    course.setdefault("reviews", []).append(review)
    course["rating"] = round(sum(r.get("rating", 5) for r in course["reviews"]) / max(1, len(course["reviews"])), 1)
    add_audit(db, user, "course_review_added", course_id)
    write_db(db)
    return jsonify({"review": review, "course": course})


@app.route("/api/admin/audit")
def admin_audit():
    user, err = require_permission("report:view")
    if err: return err
    db = read_db()
    return jsonify({"auditLogs": list(reversed(db.get("auditLogs", [])[-100:]))})


@app.route("/api/admin/settings", methods=["GET", "PUT"])
def admin_settings():
    user, err = require_permission("admin:control")
    if err: return err
    db = read_db()
    db.setdefault("systemSettings", {})
    if request.method == "PUT":
        body = request.get_json(force=True, silent=True) or {}
        for k in ["platformName", "semester", "maintenanceMode", "certificateIssuer"]:
            if k in body:
                db["systemSettings"][k] = body[k]
        add_audit(db, user, "settings_updated", "system")
        write_db(db)
    return jsonify({"settings": db["systemSettings"]})


@app.route("/api/search/global")
def global_search():
    user, err = require_permission("course:view")
    if err: return err
    db = read_db()
    q = normalize_text(request.args.get("q", ""))
    courses = []
    users = []
    if q:
        courses = [c for c in db.get("courses", []) if q in normalize_text(course_doc(c))][:8]
        if user["role"] == "admin":
            users = [safe_user(u) for u in db.get("users", []) if q in normalize_text(u.get("name","") + " " + u.get("email",""))][:8]
    return jsonify({"courses": courses, "users": users})


@app.route("/api/admin/ai-weights", methods=["GET", "PUT"])
def admin_ai_weights():
    user, err = require_permission("admin:control")
    if err: return err
    db = read_db()
    if request.method == "PUT":
        body = request.get_json(force=True, silent=True) or {}
        weights = {}
        for key in DEFAULT_AI_WEIGHTS:
            if key in body:
                try:
                    weights[key] = max(0, float(body[key]))
                except Exception:
                    weights[key] = DEFAULT_AI_WEIGHTS[key]
        db.setdefault("systemSettings", {})["aiWeights"] = {**DEFAULT_AI_WEIGHTS, **weights}
        add_audit(db, user, "ai_weights_updated", "recommendation_engine")
        write_db(db)
    return jsonify({"weights": get_ai_weights(db), "rawWeights": db.get("systemSettings", {}).get("aiWeights", DEFAULT_AI_WEIGHTS)})

@app.route("/api/admin/recommendation-history")
def admin_recommendation_history():
    user, err = require_permission("report:view")
    if err: return err
    db = read_db()
    rows = list(reversed(db.get("recommendationHistory", [])[-100:]))
    accepted = 0
    total = 0
    enrolled_pairs = {(e.get("userId"), e.get("courseId")) for e in db.get("enrollments", [])}
    for h in rows:
        for item in h.get("items", []):
            total += 1
            if (h.get("userId"), item.get("courseId")) in enrolled_pairs:
                accepted += 1
    return jsonify({"history": rows, "stats": {"totalSuggested": total, "accepted": accepted, "acceptanceRate": round(accepted / max(1, total) * 100)}})

@app.route("/api/admin/analytics")
def admin_analytics():
    user, err = require_permission("system:stats")
    if err: return err
    db = read_db()
    category_counts = {}
    level_counts = {}
    progress_buckets = {"0-25%":0, "26-50%":0, "51-75%":0, "76-100%":0}
    for c in db.get("courses", []):
        category_counts[c.get("category", "other")] = category_counts.get(c.get("category", "other"), 0) + 1
        level_counts[c.get("level", "beginner")] = level_counts.get(c.get("level", "beginner"), 0) + 1
    for e in db.get("enrollments", []):
        p = e.get("progress", 0)
        if p <= 25: progress_buckets["0-25%"] += 1
        elif p <= 50: progress_buckets["26-50%"] += 1
        elif p <= 75: progress_buckets["51-75%"] += 1
        else: progress_buckets["76-100%"] += 1
    top_courses = []
    for c in db.get("courses", []):
        cs = course_completion_stats(db, c["id"])
        top_courses.append({"id": c["id"], "title": c["title"], "students": cs["total"], "avgProgress": cs["avgProgress"], "completionRate": cs["completionRate"]})
    return jsonify({
        "analytics": {
            "categoryCounts": category_counts,
            "levelCounts": level_counts,
            "progressBuckets": progress_buckets,
            "topCourses": sorted(top_courses, key=lambda x: (x["students"], x["avgProgress"]), reverse=True)[:8],
            "events": list(reversed(db.get("events", [])[-20:]))
        }
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=os.environ.get("FLASK_DEBUG", "1") == "1")