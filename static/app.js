const $ = id => document.getElementById(id);
let token = localStorage.getItem("skillpath_py_token") || "";
let user = JSON.parse(localStorage.getItem("skillpath_py_user") || "null");
let currentEntryQuiz = null;

function escapeHtml(v){return String(v ?? "").replace(/[&<>'"]/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;","\"":"&quot;"}[m]));}
function toast(message,type="ok"){
  const el=$("toast"); if(!el)return;
  el.textContent=message; el.className="toast "+(type==="error"?"error":""); el.classList.remove("hidden");
  setTimeout(()=>el.classList.add("hidden"),3000);
}
async function api(path,options={}){
  const res=await fetch(path,{...options,headers:{"Content-Type":"application/json",...(token?{Authorization:"Bearer "+token}:{}),...(options.headers||{})}});
  const data=await res.json().catch(()=>({}));
  if(!res.ok) throw new Error(data.message||"Có lỗi xảy ra");
  return data;
}
function roleName(r){return{student:"Người học",teacher:"Giảng viên",admin:"Admin"}[r]||r}
function levelName(v){return{beginner:"Cơ bản",intermediate:"Trung bình",advanced:"Nâng cao"}[v]||v}
function categoryName(v){return{web:"Web",data:"Data",ai:"AI",design:"UI/UX",security:"Security",mobile:"Mobile"}[v]||v}
function money(v){return Number(v||0).toLocaleString("vi-VN")+"đ"}
function initials(name){return(name||"?").split(" ").map(x=>x[0]).slice(-2).join("").toUpperCase()}
function needLogin(){if(!token||!user){toast("Vui lòng đăng nhập trước.","error");showAuth();return false}return true}
function showAuth(){ $("authScreen")?.classList.remove("hidden"); $("appShell")?.classList.add("hidden"); }
function showApp(){ $("authScreen")?.classList.add("hidden"); $("appShell")?.classList.remove("hidden"); }
function switchAuthTab(tab){
  const login=tab==="login";
  $("showLogin")?.classList.toggle("active",login); $("showRegister")?.classList.toggle("active",!login);
  $("loginPanel")?.classList.toggle("active",login); $("registerPanel")?.classList.toggle("active",!login);
}
function applyRoleUI(){
  if(!user)return;
  document.querySelectorAll("[data-role-allow]").forEach(el=>{
    const allowed=el.dataset.roleAllow.split(",").map(x=>x.trim());
    el.style.display=allowed.includes(user.role)?"":"none";
  });
  const notes={
    student:"Vai trò Người học: hỏi AI, cập nhật hồ sơ, nhận gợi ý, tạo My AI Plan và đăng ký khóa học.",
    teacher:"Vai trò Giảng viên: dùng Teacher Studio, tạo/sửa khóa, thêm chương, quiz và xem học viên.",
    admin:"Vai trò Admin: toàn quyền quản trị, Admin Control Center và AI Smart Report."
  };
  if($("roleNotice")) $("roleNotice").textContent=notes[user.role]||"";
}
function updateUserUI(){
  if($("miniName")) $("miniName").textContent=user?user.name:"Chưa đăng nhập";
  if($("miniRole")) $("miniRole").textContent=user?`${roleName(user.role)} • ${user.email}`:"Chọn tài khoản demo";
  if($("avatar")) $("avatar").textContent=user?initials(user.name):"?";
  if(user){showApp();applyRoleUI()}else showAuth();
}
function guardPage(pageId){
  const pageRole={onboarding:["student","admin"],analysis:["student","admin"],entryQuiz:["student","admin"],profile:["student","admin"],myplan:["student","admin"],learning:["student","admin"],teacherStudio:["teacher","admin"],adminCenter:["admin"]};
  const allowed=pageRole[pageId];
  if(allowed&&!allowed.includes(user?.role)){toast("Tài khoản này không có quyền mở trang đó.","error");return false}
  return true;
}
function showPage(id){
  if(!guardPage(id))return;
  document.querySelectorAll(".page").forEach(p=>p.classList.remove("active"));
  document.querySelectorAll(".nav").forEach(b=>b.classList.remove("active"));
  $(id)?.classList.add("active");
  document.querySelector(`[data-page="${id}"]`)?.classList.add("active");
  const titles={dashboard:"Dashboard",assistant:"AI Assistant giải quyết yêu cầu người dùng",onboarding:"AI Onboarding",analysis:"AI Learning Analysis",entryQuiz:"AI Entry Quiz",hub:"AI Support Hub",courses:"Khóa học",profile:"Hồ sơ AI",myplan:"My AI Plan",learning:"Đang học",teacherStudio:"Teacher Studio",adminCenter:"Admin Control Center"};
  if($("pageTitle")) $("pageTitle").textContent=titles[id]||"SkillPath AI";
  if(id==="dashboard")loadDashboard();
  if(id==="courses")loadCourses();
  if(id==="profile"){fillProfile();loadAssessment();}
  if(id==="analysis")loadAnalysis();
  if(id==="myplan")loadAIPlan();
  if(id==="learning")loadLearning();
  if(id==="teacherStudio")loadTeacherStudio();
  if(id==="adminCenter")loadSmartReport();
}
function kpiCard(label,value,sub=""){return `<div class="kpi-card"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong><small>${escapeHtml(sub)}</small></div>`;}
function tagList(items,cls=""){return (items||[]).map(x=>`<span class="tag ${cls}">${escapeHtml(x)}</span>`).join("");}
function barChart(rows,labelKey="label",valueKey="value"){
  const max=Math.max(1,...(rows||[]).map(r=>Number(r[valueKey]||0)));
  return `<div class="mini-chart">${(rows||[]).map(r=>`<div class="bar-row"><span>${escapeHtml(r[labelKey])}</span><div class="bar-track"><div class="bar-fill" style="width:${Math.round(Number(r[valueKey]||0)/max*100)}%"></div></div><b>${escapeHtml(r[valueKey])}</b></div>`).join("")}</div>`;
}

async function loadDashboard(){
  if(!needLogin())return;
  try{
    const data=await api("/api/dashboard"); const d=data.dashboard;
    if($("dashboardGreeting")) $("dashboardGreeting").textContent=`Xin chào, ${user.name}`;
    if($("dashboardSubtitle")) $("dashboardSubtitle").textContent=`Bạn đang dùng vai trò ${roleName(user.role)}. Dashboard này hiển thị dữ liệu thật theo quyền tài khoản.`;
    if(data.role==="student")renderStudentDashboard(d);
    if(data.role==="teacher")renderTeacherDashboard(d);
    if(data.role==="admin")renderAdminDashboard(d);
    updateNotifyCount(d.kpis?.unreadNotifications || 0);
  }catch(e){toast(e.message,"error")}
}
function renderStudentDashboard(d){
  $("dashboardKpis").innerHTML=[
    kpiCard("Khóa đã đăng ký",d.kpis.enrolledCourses,"Tổng khóa đang theo học"),
    kpiCard("Đang học",d.kpis.activeCourses,"Khóa chưa hoàn thành"),
    kpiCard("Đã hoàn thành",d.kpis.completedCourses,"Có thể nhận chứng chỉ"),
    kpiCard("Tiến độ TB",d.kpis.avgProgress+"%","Theo enrollment")
  ].join("");
  $("dashboardMainTitle").textContent="AI Mentor & bài học tiếp theo";
  $("dashboardMain").innerHTML=(d.nextLessons||[]).map(x=>`<div class="ai-card"><strong>${escapeHtml(x.lesson)}</strong><small>${escapeHtml(x.courseTitle)}</small><p>${escapeHtml(x.module)}</p><button class="btn soft" onclick="showPage('learning')">Vào Learning Room</button></div>`).join("")||"<p>Chưa có bài học tiếp theo. Hãy mở AI Analysis để nhận gợi ý.</p>";
  $("dashboardSide").innerHTML=(d.notifications||[]).map(n=>`<div class="notify-item ${n.read?'read':''}"><strong>${escapeHtml(n.title)}</strong><p>${escapeHtml(n.message)}</p><small>${escapeHtml(n.createdAt)}</small></div>`).join("")||"<p>Chưa có thông báo.</p>";
}
function renderTeacherDashboard(d){
  $("dashboardKpis").innerHTML=[kpiCard("Khóa của tôi",d.kpis.myCourses,"Teacher Studio"),kpiCard("Tổng học viên",d.kpis.totalStudents,"Trong các khóa của tôi"),kpiCard("Tiến độ TB",d.kpis.avgProgress+"%","Theo học viên"),kpiCard("Chờ duyệt",d.kpis.pendingCourses,"Khóa cần admin duyệt")].join("");
  $("dashboardMainTitle").textContent="Khóa học của giảng viên";
  $("dashboardMain").innerHTML=(d.courses||[]).map(c=>`<div class="ai-card"><strong>${escapeHtml(c.title)}</strong><p>${escapeHtml(c.description)}</p><div class="tags"><span class="tag">${escapeHtml(c.status)}</span><span class="tag green">${c.stats.total} học viên</span><span class="tag yellow">${c.stats.avgProgress}% tiến độ</span></div><button class="btn soft" onclick="showPage('teacherStudio')">Mở Teacher Studio</button></div>`).join("")||"<p>Chưa có khóa học.</p>";
  $("dashboardSide").innerHTML=`<div class="ai-card"><strong>Gợi ý AI cho giảng viên</strong><p>Nên bổ sung quiz ngắn, outcomes rõ ràng và bài tập thực hành để tăng tỷ lệ hoàn thành khóa học.</p><button class="btn primary" onclick="sendAssistant('Tạo syllabus cho khóa học của tôi')">AI tạo syllabus</button></div>`;
}
function renderAdminDashboard(d){
  $("dashboardKpis").innerHTML=[kpiCard("Người dùng",d.kpis.totalUsers,"Toàn hệ thống"),kpiCard("Khóa học",d.kpis.totalCourses,"Tổng khóa"),kpiCard("Lượt đăng ký",d.kpis.totalEnrollments,"Enrollment"),kpiCard("Chờ duyệt",d.kpis.pendingCourses,"Khóa học pending"),kpiCard("Tài khoản khóa",d.kpis.lockedUsers,"Cần kiểm tra"),kpiCard("AI Chat",d.kpis.aiConversations,"Lượt hỗ trợ")].join("");
  $("dashboardMainTitle").textContent="AI Smart Report";
  $("dashboardMain").innerHTML=`<div class="ai-card"><strong>${escapeHtml(d.smartReport.title)}</strong><p>${escapeHtml(d.smartReport.summary)}</p><div class="tags">${tagList(d.smartReport.suggestions,"green")}</div><button class="btn primary" onclick="showPage('adminCenter')">Mở Admin Control</button></div>`;
  $("dashboardSide").innerHTML=(d.auditLogs||[]).map(a=>`<div class="audit-row"><strong>${escapeHtml(a.action)}</strong><span>${escapeHtml(a.actorName)}</span><small>${escapeHtml(a.target)} • ${escapeHtml(a.time)}</small></div>`).join("")||"<p>Chưa có nhật ký.</p>";
}
function updateNotifyCount(n){ if($("notifyCount")) $("notifyCount").textContent=n; }
async function openNotifications(){try{const data=await api("/api/notifications");$("modalBody").innerHTML=`<h2>Thông báo</h2>${data.notifications.map(n=>`<div class="notify-item ${n.read?'read':''}"><strong>${escapeHtml(n.title)}</strong><p>${escapeHtml(n.message)}</p><small>${escapeHtml(n.createdAt)}</small>${!n.read?`<button class="btn soft" onclick="markNotificationRead('${n.id}')">Đánh dấu đã đọc</button>`:""}</div>`).join("")||"<p>Chưa có thông báo.</p>"}`;$("modal").classList.remove("hidden");}catch(e){toast(e.message,"error")}}
async function markNotificationRead(id){try{await api(`/api/notifications/${id}/read`,{method:"PUT",body:JSON.stringify({})});toast("Đã đọc");openNotifications();loadDashboard();}catch(e){toast(e.message,"error")}}

function careerToMajor(career){if((career||"").includes("AI"))return"ai";if((career||"").includes("Data"))return"data";if((career||"").includes("UI"))return"design";if((career||"").includes("Security"))return"security";return"web";}
async function login(email,password){try{const data=await api("/api/login",{method:"POST",body:JSON.stringify({email:email||$("loginEmailInput").value.trim(),password:password||$("loginPasswordInput").value})});token=data.token;user=data.user;localStorage.setItem("skillpath_py_token",token);localStorage.setItem("skillpath_py_user",JSON.stringify(user));updateUserUI();fillProfile();loadCourses();showPage("dashboard");toast("Đăng nhập thành công - "+roleName(user.role));}catch(e){toast(e.message,"error")}}
async function register(){try{const body={name:$("regName").value.trim(),email:$("regEmail").value.trim(),password:$("regPassword").value,role:$("regRole").value,careerTarget:$("regCareer").value,level:$("regLevel").value,major:careerToMajor($("regCareer").value),skills:$("regSkills").value.split(",").map(x=>x.trim()).filter(Boolean),interests:[],goal:$("regGoal").value,hoursPerWeek:8,learningStyle:"project"};if(body.password.length<6){toast("Mật khẩu nên có ít nhất 6 ký tự.","error");return}await api("/api/register",{method:"POST",body:JSON.stringify(body)});toast("Đăng ký thành công. Đang đăng nhập...");await login(body.email,body.password);}catch(e){toast(e.message,"error")}}
function logout(){token="";user=null;localStorage.removeItem("skillpath_py_token");localStorage.removeItem("skillpath_py_user");updateUserUI();toast("Đã đăng xuất")}
function fillProfile(){if(!user)return; if($("profileName"))$("profileName").value=user.name||""; if($("careerTarget"))$("careerTarget").value=user.careerTarget||"Web Fullstack Developer"; if($("profileMajor"))$("profileMajor").value=user.major||"web"; if($("profileLevel"))$("profileLevel").value=user.level||"beginner"; if($("hoursPerWeek"))$("hoursPerWeek").value=user.hoursPerWeek||8; if($("learningStyle"))$("learningStyle").value=user.learningStyle||"project"; if($("skills"))$("skills").value=(user.skills||[]).join(", "); if($("interests"))$("interests").value=(user.interests||[]).join(", "); if($("goal"))$("goal").value=user.goal||"";}
async function saveProfile(){if(!needLogin())return;try{const body={name:$("profileName").value,careerTarget:$("careerTarget").value,major:$("profileMajor").value,level:$("profileLevel").value,hoursPerWeek:+$("hoursPerWeek").value,learningStyle:$("learningStyle").value,skills:$("skills").value.split(",").map(x=>x.trim()).filter(Boolean),interests:$("interests").value.split(",").map(x=>x.trim()).filter(Boolean),goal:$("goal").value};const data=await api("/api/profile",{method:"PUT",body:JSON.stringify(body)});user=data.user;localStorage.setItem("skillpath_py_user",JSON.stringify(user));updateUserUI();toast("Đã lưu hồ sơ AI");loadAssessment();}catch(e){toast(e.message,"error")}}
async function loadAssessment(){if(!needLogin())return;try{const data=await api("/api/ai/assessment");const a=data.assessment;$("assessmentBox").innerHTML=`<div class="ai-card"><strong>Mức sẵn sàng: ${a.readiness}%</strong><p>${escapeHtml(a.levelText)}</p><h4>Điểm mạnh</h4><div class="tags">${tagList(a.strengths,"green")}</div><h4>Cần bổ sung</h4><div class="tags">${tagList(a.weaknesses,"yellow")}</div></div>`;}catch(e){if($("assessmentBox"))$("assessmentBox").innerHTML=e.message}}
async function finishOnboarding(){if(!needLogin())return;try{const body={careerTarget:$("onCareer").value,major:$("onMajor").value,level:$("onLevel").value,hoursPerWeek:+$("onHours").value,skills:$("onSkills").value.split(",").map(x=>x.trim()).filter(Boolean),interests:$("onInterests").value.split(",").map(x=>x.trim()).filter(Boolean),goal:$("onGoal").value,learningStyle:"project"};const data=await api("/api/onboarding",{method:"POST",body:JSON.stringify(body)});user=data.user;localStorage.setItem("skillpath_py_user",JSON.stringify(user));$("onboardingResult").innerHTML=renderPlanHtml(data.plan);toast("AI Onboarding hoàn tất");}catch(e){toast(e.message,"error")}}

async function sendAssistant(text){
  if(!needLogin())return;
  const input=$("chatInput");
  const msg=(text||input.value||"").trim();
  if(!msg)return;
  if(!text)input.value="";
  $("chatBox").innerHTML+=`<div class="msg user">${escapeHtml(msg)}</div>`;
  try{
    const data=await api("/api/ai/assistant",{method:"POST",body:JSON.stringify({message:msg})});
    const ai=data.payload?.realAI||{};
    const usedRealAI=ai.used===true;
    const configured=ai.enabled===true;
    $("intentPreview").textContent=`Intent: ${data.intent} • Topic: ${data.topic}${usedRealAI?` • ${ai.provider||"AI thật"}: ${ai.model}`:configured?" • AI nội bộ dự phòng":" • AI nội bộ"}`;
    let note="";
    if(usedRealAI){
      note=`<br><small>Đã trả lời bằng AI thật (${escapeHtml(ai.provider||"AI")} - ${escapeHtml(ai.model||"")}).</small>`;
    }else if(configured){
      note=`<br><small>AI thật đã cấu hình nhưng lần này không trả lời được, nên hệ thống dùng AI nội bộ dự phòng.${ai.lastError?` Lỗi: ${escapeHtml(ai.lastError).slice(0,180)}`:""}</small>`;
    }else{
      note=`<br><small>Đang dùng AI nội bộ. Muốn dùng Gemini hãy cấu hình GEMINI_API_KEY trong file .env.</small>`;
    }
    $("chatBox").innerHTML+=`<div class="msg bot">${escapeHtml(data.answer)}${note}</div>`;
    renderStructured(data);
  }catch(e){
    $("chatBox").innerHTML+=`<div class="msg bot error">${escapeHtml(e.message)}</div>`;
    toast(e.message,"error")
  }
  $("chatBox").scrollTop=$("chatBox").scrollHeight;
}
function renderStructured(data){$("aiStructured").classList.remove("empty");$("aiStructured").innerHTML=`<div class="ai-card"><strong>Intent: ${escapeHtml(data.intent)}</strong><p>Topic: ${escapeHtml(data.topic)}</p></div>${(data.cards||[]).map(c=>`<div class="ai-card"><strong>${escapeHtml(c.title)}</strong><small>${escapeHtml(c.subtitle||"")}</small><p>${escapeHtml(c.reason||"")}</p>${c.score!==undefined?`<span class="score">AI Score ${c.score}/100</span>`:""}</div>`).join("")}${renderAIActions(data)}`;if(data.payload?.quiz)$("aiStructured").innerHTML+=renderQuizPayload(data.payload.quiz);}
function renderQuizPayload(quiz){return `<div class="ai-card"><strong>Quiz AI tạo</strong>${quiz.map((q,i)=>`<p><b>${i+1}. ${escapeHtml(q.q)}</b><br>${q.options.map((o,j)=>`${String.fromCharCode(65+j)}. ${escapeHtml(o)}`).join("<br>")}</p>`).join("")}</div>`}
function renderAIActions(data){const acts=data.actions||[];return acts.length?`<div class="button-row">${acts.map(a=>`<button class="btn soft" onclick="runAIAction('${escapeHtml(a)}')">${escapeHtml(a)}</button>`).join("")}</div>`:"";}
async function runAIAction(action){try{let key="";if(action.includes("Lưu"))key="save_plan";else if(action.includes("đăng ký"))key="enroll_first";else if(action.includes("quiz"))key="entry_quiz";else if(action.includes("báo cáo")||action.includes("report"))key="admin_report";if(!key)return;const data=await api("/api/ai/action",{method:"POST",body:JSON.stringify({action:key,topic:user?.major||"web"})});toast(data.message||"AI đã xử lý");if(data.plan)renderAIPlan(data.plan);if(data.quiz)renderEntryQuizFromAction(data.quiz);if(data.report)renderAdminReport(data.report);}catch(e){toast(e.message,"error")}}
function renderEntryQuizFromAction(item){$("aiStructured").innerHTML+=renderQuizPayload(item.quiz)}
function renderAdminReport(report){$("aiStructured").innerHTML+=`<div class="ai-card"><strong>${escapeHtml(report.title)}</strong><p>${escapeHtml(report.summary)}</p><div class="tags">${tagList(report.suggestions,"green")}</div></div>`}

async function loadCourses(){if(!needLogin())return;try{const q=$("courseSearch")?.value||"";const cat=$("courseCategory")?.value||"all";const level=$("courseLevel")?.value||"all";const data=await api(`/api/courses?q=${encodeURIComponent(q)}&category=${cat}&level=${level}`);$("courseList").innerHTML=data.courses.map(courseCard).join("")||"<p>Không có khóa học.</p>";}catch(e){toast(e.message,"error")}}
function courseCard(c){return `<div class="course-card"><img src="${escapeHtml(c.image)}" onerror="this.style.display='none'"/><div><div class="tags"><span class="tag">${categoryName(c.category)}</span><span class="tag yellow">${levelName(c.level)}</span><span class="tag green">⭐ ${c.rating}</span></div><h3>${escapeHtml(c.title)}</h3><p>${escapeHtml(c.description)}</p><div class="course-meta"><span>${c.duration} giờ</span><span>${money(c.price)}</span><span>${c.students} HV</span></div><button class="btn primary" onclick="openCourse('${c.id}')">Chi tiết</button></div></div>`;}
async function openCourse(id){try{const data=await api(`/api/courses/${id}`);const c=data.course;const related=await api(`/api/course/${id}/related`).catch(()=>({related:[]}));$("modalBody").innerHTML=`<h2>${escapeHtml(c.title)}</h2><img class="modal-img" src="${escapeHtml(c.image)}"><p>${escapeHtml(c.description)}</p><div class="tags">${tagList(c.tags||[])}${tagList(c.outcomes||[],"green")}</div><h3>Chương học</h3>${(c.modules||[]).map(m=>`<div class="ai-card"><strong>${escapeHtml(m.title)}</strong><p>${(m.lessons||[]).map(escapeHtml).join(" • ")}</p></div>`).join("")}<h3>Khóa liên quan AI</h3>${(related.related||[]).map(r=>`<div class="skill-mini"><strong>${escapeHtml(r.title)}</strong><span>${r.ai?.score||0}/100</span></div>`).join("")||"<p>Chưa có dữ liệu.</p>"}${renderReviews(c)}<div class="button-row"><button class="btn primary" onclick="enroll('${c.id}')">Đăng ký học</button><button class="btn soft" onclick="addCourseReview('${c.id}')">Đánh giá</button></div>`;$("modal").classList.remove("hidden");}catch(e){toast(e.message,"error")}}
function renderReviews(course){return `<h3>Đánh giá</h3>${(course.reviews||[]).map(r=>`<div class="notify-item"><strong>${escapeHtml(r.userName)} • ${r.rating}⭐</strong><p>${escapeHtml(r.comment)}</p></div>`).join("")||"<p>Chưa có đánh giá.</p>"}`}
async function enroll(id){try{await api("/api/enrollments",{method:"POST",body:JSON.stringify({courseId:id})});toast("Đăng ký thành công");$("modal").classList.add("hidden");loadLearning();}catch(e){toast(e.message,"error")}}
async function addCourseReview(courseId){const rating=prompt("Nhập số sao 1-5:","5");if(!rating)return;const comment=prompt("Nhập nhận xét khóa học:","Khóa học hữu ích và dễ hiểu.");try{await api(`/api/courses/${courseId}/review`,{method:"POST",body:JSON.stringify({rating:Number(rating),comment})});toast("Đã gửi đánh giá khóa học");openCourse(courseId);}catch(e){toast(e.message,"error")}}

async function loadAnalysis(){if(!needLogin())return;try{const data=await api("/api/ai/analysis");renderAnalysis(data.analysis);}catch(e){toast(e.message,"error")}}
function renderAnalysis(a){$("analysisContent").classList.remove("empty");$("analysisContent").innerHTML=`<div class="grid-2"><div class="ai-card"><strong>Hồ sơ mục tiêu</strong><p><b>Mục tiêu:</b> ${escapeHtml(a.profile.careerTarget)}<br><b>Lĩnh vực:</b> ${categoryName(a.profile.major)}<br><b>Trình độ:</b> ${levelName(a.profile.level)}<br><b>Thời gian học:</b> ${a.profile.hoursPerWeek} giờ/tuần</p></div><div class="ai-card"><strong>${escapeHtml(a.mentor.title)}</strong><p>${escapeHtml(a.mentor.message)}</p></div></div><div class="ai-card"><strong>Mức sẵn sàng: ${a.assessment.readiness}%</strong><p>${escapeHtml(a.assessment.levelText)}</p><div class="tags">${tagList(a.assessment.strengths,"green")}${tagList(a.assessment.weaknesses,"yellow")}</div>${barChart([{label:"Đã có",value:a.charts.skillDone},{label:"Còn thiếu",value:a.charts.skillMissing}])}</div><h3>Top khóa học AI đề xuất kèm lý do</h3>${a.recommendations.map(c=>`<div class="ai-card"><div class="section-head"><div><strong>${escapeHtml(c.title)}</strong><p>${escapeHtml(c.ai.explanation)}</p><div class="tags">${tagList(c.ai.reasons,"green")}</div></div><span class="score">${c.ai.score}/100</span></div>${barChart(Object.entries(c.ai.factors).map(([label,value])=>({label,value:Math.round(value*100)})))}</div>`).join("")}<h3>Lộ trình học cá nhân</h3>${a.learningPath.map(p=>`<div class="roadmap-step"><b>Tuần ${p.step}: ${escapeHtml(p.title)}</b><p>${escapeHtml(p.reason)} • Kết quả: ${escapeHtml(p.outcome)}</p></div>`).join("")}`;}
async function loadRecommendationHistory(){try{const data=await api("/api/ai/recommendation-history");$("analysisContent").innerHTML=`<h3>Lịch sử AI gợi ý của tôi</h3>${data.history.map(h=>`<div class="ai-card"><strong>${escapeHtml(h.source)} • ${escapeHtml(h.createdAt)}</strong>${h.items.map(i=>`<div class="skill-mini"><span>${escapeHtml(i.courseTitle)}</span><b>${i.score}/100</b></div>`).join("")}</div>`).join("")||"<p>Chưa có lịch sử gợi ý.</p>"}`;}catch(e){toast(e.message,"error")}}

async function createEntryQuiz(){if(!needLogin())return;try{const topic=$("entryQuizTopic").value||user.major||"web";const data=await api(`/api/ai/entry-quiz?topic=${encodeURIComponent(topic)}`);currentEntryQuiz=data.quiz;renderEntryQuiz(currentEntryQuiz);toast("AI đã tạo quiz đầu vào");}catch(e){toast(e.message,"error")}}
function renderEntryQuiz(qz){$("entryQuizBox").classList.remove("empty");$("entryQuizBox").innerHTML=(qz.quiz||[]).map((q,i)=>`<div class="ai-card"><strong>${i+1}. ${escapeHtml(q.q)}</strong><select id="entryAnswer_${i}">${q.options.map((o,j)=>`<option value="${j}">${String.fromCharCode(65+j)}. ${escapeHtml(o)}</option>`).join("")}</select></div>`).join("");}
async function submitEntryQuiz(){if(!currentEntryQuiz){toast("Bạn cần tạo quiz trước.","error");return}try{const answers=currentEntryQuiz.quiz.map((_,i)=>Number($(`entryAnswer_${i}`).value));const data=await api("/api/ai/entry-quiz",{method:"POST",body:JSON.stringify({quizId:currentEntryQuiz.id,answers})});user=data.user;localStorage.setItem("skillpath_py_user",JSON.stringify(user));updateUserUI();$("entryQuizResult").classList.remove("empty");$("entryQuizResult").innerHTML=`<div class="ai-card"><strong>Điểm: ${data.score}/100</strong><p>AI xác định trình độ mới: <b>${levelName(data.inferredLevel)}</b></p><p>Hệ thống đã cập nhật hồ sơ và tạo lại My AI Plan.</p></div>${renderPlanHtml(data.plan)}`;toast("Đã chấm quiz và cập nhật trình độ");}catch(e){toast(e.message,"error")}}

async function saveAIPlan(){try{const data=await api("/api/ai/plan",{method:"POST",body:JSON.stringify({})});renderAIPlan(data.plan);toast("Đã tạo và lưu My AI Plan")}catch(e){toast(e.message,"error")}}
async function saveRealAIPlan(){try{const data=await api("/api/ai/plan",{method:"POST",body:JSON.stringify({useRealAI:true})});renderAIPlan(data.plan);toast(data.provider?.enabled?"Đã tạo lộ trình bằng AI thật":"Chưa có API key, hệ thống dùng AI nội bộ để tạo lộ trình")}catch(e){toast(e.message,"error")}}
async function loadAIPlan(){try{const data=await api("/api/ai/plan");if(!data.plan){$("myPlanContent").innerHTML="Chưa có kế hoạch. Bấm “Tạo/Lưu kế hoạch AI”.";return}renderAIPlan(data.plan)}catch(e){toast(e.message,"error")}}
function renderPlanHtml(plan){const provider=plan.provider?`<p><b>Nguồn AI:</b> ${escapeHtml(plan.provider.enabled?`${plan.provider.provider||"AI thật"} - ${plan.provider.model}`:`AI nội bộ - ${plan.provider.reason||plan.provider.model}`)}</p>`:"";const summary=plan.summary?`<p><b>Tóm tắt:</b> ${escapeHtml(plan.summary)}</p>`:"";const note=plan.realAiNote?`<p><b>Ghi chú:</b> ${escapeHtml(plan.realAiNote)}</p>`:"";const advice=(plan.mentorAdvice||[]).length?`<h3>Lời khuyên AI Mentor</h3><div class="ai-card"><div class="tags">${tagList(plan.mentorAdvice,"green")}</div></div>`:"";return `<div class="ai-card"><strong>Mục tiêu: ${escapeHtml(plan.target)}</strong><p>Mức sẵn sàng: ${plan.readiness}% • ${escapeHtml(plan.levelText)}</p>${provider}${summary}${note}</div><h3>Kế hoạch theo tuần</h3>${(plan.weeklyTasks||[]).map(w=>`<div class="roadmap-step"><b>${escapeHtml(w.title)}</b><p>${(w.tasks||[]).map(escapeHtml).join(" • ")}</p><small>Kết quả mong đợi: ${escapeHtml(w.expectedOutcome)}</small></div>`).join("")}${advice}`;}
function renderAIPlan(plan){if($("myPlanContent")){ $("myPlanContent").classList.remove("empty"); $("myPlanContent").innerHTML=renderPlanHtml(plan);} }
async function loadLearning(){if(!needLogin())return;try{const data=await api("/api/enrollments");$("learningList").innerHTML=data.enrollments.map(e=>{const c=e.course||{};return `<div class="learning-card"><div class="section-head"><div><h3>${escapeHtml(c.title)}</h3><p>Tiến độ ${e.progress}% • Quiz ${e.quizScore||0}/100</p></div><button class="btn soft" onclick="loadCourseNotes('${c.id}')">Ghi chú</button></div><div class="progress"><span style="width:${e.progress}%"></span></div>${(c.modules||[]).map(m=>`<div class="ai-card"><strong>${escapeHtml(m.title)}</strong>${(m.lessons||[]).map(l=>`<div class="skill-mini"><span>${escapeHtml(l)}</span>${(e.completedLessons||[]).includes(l)?"<b>Đã xong</b>":`<button class="btn soft" onclick="completeLesson('${c.id}','${escapeHtml(l)}')">Hoàn thành</button>`}</div>`).join("")}</div>`).join("")}${(c.quiz||[]).length?`<div class="ai-card"><strong>Quiz cuối khóa</strong>${c.quiz.map((q,i)=>`<label>${escapeHtml(q.q)}<select id="quiz_${c.id}_${i}">${q.options.map((o,j)=>`<option value="${j}">${escapeHtml(o)}</option>`).join("")}</select></label>`).join("")}<button class="btn primary" onclick="submitCourseQuiz('${c.id}',${c.quiz.length})">Nộp quiz</button></div>`:""}${e.progress>=100?`<button class="btn primary" onclick="printCertificate('${c.id}')">In chứng chỉ</button>`:""}</div>`}).join("")||"<p>Bạn chưa đăng ký khóa học nào.</p>";}catch(e){toast(e.message,"error")}}
async function completeLesson(courseId,lesson){try{await api(`/api/learning/${courseId}/complete`,{method:"POST",body:JSON.stringify({lesson})});toast("Đã hoàn thành bài học");loadLearning();}catch(e){toast(e.message,"error")}}
async function submitCourseQuiz(courseId,total){try{const answers=[];for(let i=0;i<total;i++)answers.push(Number(document.getElementById(`quiz_${courseId}_${i}`).value));const data=await api(`/api/learning/${courseId}/quiz`,{method:"POST",body:JSON.stringify({answers})});toast(`Quiz: ${data.score}/100`);loadLearning();}catch(e){toast(e.message,"error")}}
function printCertificate(courseId){window.open(`/certificate/${courseId}/print`,"_blank")}
async function saveLearningNote(courseId,lesson){const content=prompt("Nhập ghi chú cho bài học này:");if(!content)return;try{await api(`/api/learning/${courseId}/notes`,{method:"POST",body:JSON.stringify({lesson,content})});toast("Đã lưu ghi chú học tập")}catch(e){toast(e.message,"error")}}
async function loadCourseNotes(courseId){try{const data=await api(`/api/learning/${courseId}/notes`);$("modalBody").innerHTML=`<h2>Ghi chú học tập</h2>${data.notes.map(n=>`<div class="ai-card"><strong>${escapeHtml(n.lesson)}</strong><p>${escapeHtml(n.content)}</p><small>${escapeHtml(n.createdAt)}</small></div>`).join("")||"<p>Chưa có ghi chú.</p>"}`;$("modal").classList.remove("hidden");}catch(e){toast(e.message,"error")}}
async function evaluateEssay(){try{const data=await api("/api/ai/action",{method:"POST",body:JSON.stringify({action:"evaluate_essay",question:$("essayQuestion").value,answer:$("essayAnswer").value,topic:user?.major||"web"})});const e=data.evaluation.evaluation;$("essayResult").innerHTML=`<div class="ai-card"><strong>Điểm: ${e.score}/100</strong><p>${e.feedback.map(escapeHtml).join("<br>")}</p><p><b>Gợi ý cải thiện:</b> ${escapeHtml(e.improvedAnswer)}</p></div>`;toast("AI đã chấm câu trả lời");}catch(err){toast(err.message,"error")}}

async function loadTeacherStudio(){try{const data=await api("/api/teacher/courses");$("teacherStudioContent").innerHTML=`${renderTeacherCreateForm()}${data.courses.map(renderTeacherCourse).join("")||"<p>Chưa có khóa học.</p>"}`;data.courses.forEach(c=>{const el=$(`t_level_${c.id}`);if(el)el.value=c.level;const cat=$(`t_category_${c.id}`);if(cat)cat.value=c.category;});}catch(e){toast(e.message,"error")}}
function renderTeacherCreateForm(){return `<div class="studio-card highlight"><h3>Tạo khóa học mới</h3><div class="form-grid"><label>Tên khóa<input id="newTitle" placeholder="Ví dụ: ReactJS Project Masterclass"></label><label>Lĩnh vực<select id="newCategory"><option value="web">Web</option><option value="ai">AI</option><option value="data">Data</option><option value="design">UI/UX</option><option value="security">Security</option></select></label><label>Cấp độ<select id="newLevel"><option value="beginner">Cơ bản</option><option value="intermediate">Trung bình</option><option value="advanced">Nâng cao</option></select></label><label>Thời lượng<input id="newDuration" type="number" value="30"></label><label class="span-2">Ảnh khóa học<input id="newImage" placeholder="Link ảnh"></label><label class="span-2">Mô tả<textarea id="newDesc" rows="3"></textarea></label><label class="span-2">Tags<input id="newTags" placeholder="react, javascript, frontend"></label><label class="span-2">Outcomes<input id="newOutcomes" placeholder="Xây dựng project, Hiểu REST API"></label></div><button class="btn primary" onclick="createTeacherCourse()">Gửi khóa học để duyệt</button></div>`;}
function renderTeacherCourse(c){return `<div class="studio-card"><div class="section-head"><div><h3>${escapeHtml(c.title)}</h3><p>${escapeHtml(c.description||"")}</p><div class="tags"><span class="tag">${escapeHtml(c.status)}</span><span class="tag green">${c.stats.total} học viên</span><span class="tag yellow">TB ${c.stats.avgProgress}%</span></div></div><button class="btn soft" onclick="loadCourseStudents('${c.id}')">Học viên</button></div><div class="form-grid"><label>Tên khóa<input id="t_title_${c.id}" value="${escapeHtml(c.title)}"></label><label>Lĩnh vực<select id="t_category_${c.id}"><option value="web">Web</option><option value="ai">AI</option><option value="data">Data</option><option value="design">UI/UX</option><option value="security">Security</option></select></label><label>Cấp độ<select id="t_level_${c.id}"><option value="beginner">Cơ bản</option><option value="intermediate">Trung bình</option><option value="advanced">Nâng cao</option></select></label><label>Ảnh<input id="t_image_${c.id}" value="${escapeHtml(c.image||"")}"></label><label class="span-2">Mô tả<textarea id="t_desc_${c.id}" rows="3">${escapeHtml(c.description||"")}</textarea></label><label class="span-2">Thêm chương<input id="t_module_${c.id}" placeholder="Tên chương mới"></label><label class="span-2">Bài học<input id="t_lessons_${c.id}" placeholder="Bài 1, Bài 2, Bài 3"></label><label class="span-2">Câu hỏi quiz<input id="t_quiz_${c.id}" placeholder="Nhập câu hỏi quiz"></label></div><div class="button-row"><button class="btn primary" onclick="saveTeacherCourse('${c.id}')">Lưu sửa</button><button class="btn soft" onclick="addModule('${c.id}')">Thêm chương</button><button class="btn soft" onclick="addQuiz('${c.id}')">Thêm quiz</button><button class="btn soft" onclick="sendAssistant('Tạo syllabus cho khóa ${escapeHtml(c.title)}')">AI tạo syllabus</button></div><div id="students_${c.id}"></div></div>`;}
async function createTeacherCourse(){try{const body={title:$("newTitle").value,category:$("newCategory").value,level:$("newLevel").value,duration:+$("newDuration").value,image:$("newImage").value||"https://images.unsplash.com/photo-1522202176988-66273c2fd55f?w=1200",description:$("newDesc").value,tags:$("newTags").value.split(",").map(x=>x.trim()).filter(Boolean),outcomes:$("newOutcomes").value.split(",").map(x=>x.trim()).filter(Boolean)};await api("/api/courses",{method:"POST",body:JSON.stringify(body)});toast("Đã tạo khóa học. Nếu là giảng viên, khóa sẽ chờ Admin duyệt.");loadTeacherStudio();}catch(e){toast(e.message,"error")}}
async function saveTeacherCourse(id){try{await api(`/api/teacher/courses/${id}`,{method:"PUT",body:JSON.stringify({title:$(`t_title_${id}`).value,category:$(`t_category_${id}`).value,level:$(`t_level_${id}`).value,image:$(`t_image_${id}`).value,description:$(`t_desc_${id}`).value})});toast("Đã lưu khóa học");loadTeacherStudio()}catch(e){toast(e.message,"error")}}
async function addModule(id){try{await api(`/api/teacher/courses/${id}/module`,{method:"POST",body:JSON.stringify({title:$(`t_module_${id}`).value,lessons:$(`t_lessons_${id}`).value.split(",").map(x=>x.trim()).filter(Boolean)})});toast("Đã thêm chương");loadTeacherStudio()}catch(e){toast(e.message,"error")}}
async function addQuiz(id){try{await api(`/api/teacher/courses/${id}/quiz`,{method:"POST",body:JSON.stringify({q:$(`t_quiz_${id}`).value,options:["Đáp án đúng","Đáp án sai 1","Đáp án sai 2","Đáp án sai 3"],answer:0})});toast("Đã thêm quiz");loadTeacherStudio()}catch(e){toast(e.message,"error")}}
async function loadCourseStudents(id){try{const data=await api(`/api/teacher/courses/${id}/students`);$(`students_${id}`).innerHTML=`<div class="ai-card"><strong>Học viên</strong><p>Tổng: ${data.stats.total}, tiến độ TB: ${data.stats.avgProgress}%</p>${data.students.map(s=>`<div class="skill-mini"><strong>${escapeHtml(s.user?.name||"N/A")}</strong><span>${s.progress}%</span></div>`).join("")||"Chưa có học viên"}</div>`}catch(e){toast(e.message,"error")}}

async function loadAdminCenterUsers(){try{const data=await api("/api/admin/users");$("adminCenterContent").innerHTML=`<div class="table-wrap"><table class="table"><thead><tr><th>Tên</th><th>Email</th><th>Vai trò</th><th>Trạng thái</th><th>Thao tác</th></tr></thead><tbody>${data.users.map(u=>`<tr><td>${escapeHtml(u.name)}</td><td>${escapeHtml(u.email)}</td><td>${u.role}</td><td>${u.status||"active"}</td><td><button class="btn soft" onclick="toggleUserStatus('${u.id}','${u.status==="locked"?"active":"locked"}')">${u.status==="locked"?"Mở khóa":"Khóa"}</button><button class="btn soft" onclick="changeUserRole('${u.id}')">Đổi vai trò</button></td></tr>`).join("")}</tbody></table></div>`}catch(e){toast(e.message,"error")}}
async function toggleUserStatus(id,status){try{await api(`/api/admin/users/${id}`,{method:"PUT",body:JSON.stringify({status})});toast("Đã cập nhật trạng thái");loadAdminCenterUsers()}catch(e){toast(e.message,"error")}}
async function changeUserRole(id){const role=prompt("Nhập vai trò mới: student, teacher hoặc admin");if(!role)return;try{await api(`/api/admin/users/${id}`,{method:"PUT",body:JSON.stringify({role})});toast("Đã đổi vai trò");loadAdminCenterUsers()}catch(e){toast(e.message,"error")}}
async function loadAdminCenterCourses(){try{const data=await api("/api/admin/courses");$("adminCenterContent").innerHTML=`<div class="table-wrap"><table class="table"><thead><tr><th>Khóa học</th><th>GV</th><th>Trạng thái</th><th>Học viên</th><th>TB tiến độ</th><th>Thao tác</th></tr></thead><tbody>${data.courses.map(c=>`<tr><td>${escapeHtml(c.title)}</td><td>${escapeHtml(c.teacherName||"")}</td><td>${c.status}</td><td>${c.stats.total}</td><td>${c.stats.avgProgress}%</td><td><button class="btn soft" onclick="approveCourse('${c.id}')">Duyệt</button><button class="btn ghost" onclick="deleteCourse('${c.id}')">Xóa</button></td></tr>`).join("")}</tbody></table></div>`}catch(e){toast(e.message,"error")}}
async function approveCourse(id){try{await api(`/api/admin/courses/${id}`,{method:"PUT",body:JSON.stringify({status:"approved"})});toast("Đã duyệt khóa học");loadAdminCenterCourses()}catch(e){toast(e.message,"error")}}
async function deleteCourse(id){if(!confirm("Xóa khóa học này?"))return;try{await api(`/api/admin/courses/${id}`,{method:"DELETE"});toast("Đã xóa khóa học");loadAdminCenterCourses()}catch(e){toast(e.message,"error")}}
async function loadSmartReport(){try{const data=await api("/api/admin/report");const r=data.report;$("adminCenterContent").innerHTML=`<div class="ai-card"><strong>${escapeHtml(r.title)}</strong><p>${escapeHtml(r.summary)}</p><div class="tags">${tagList(r.suggestions,"green")}</div></div><h3>Người học có nguy cơ bỏ dở</h3>${r.riskLearners.map(x=>`<div class="skill-mini"><strong>${escapeHtml(x.user.name)} - ${escapeHtml(x.course.title)}</strong><span>${x.progress}%</span></div>`).join("")||"<p>Không có dữ liệu rủi ro.</p>"}<h3>Khóa học tiến độ thấp</h3>${r.lowProgressCourses.map(c=>`<div class="skill-mini"><strong>${escapeHtml(c.title)}</strong><span>${c.avgProgress}%</span></div>`).join("")||"<p>Không có khóa tiến độ thấp.</p>"}`;}catch(e){toast(e.message,"error")}}
async function loadAnalytics(){try{const data=await api("/api/admin/analytics");const a=data.analytics;$("adminCenterContent").innerHTML=`<h3>Biểu đồ thống kê hệ thống</h3><div class="grid-2"><div class="ai-card"><strong>Khóa học theo lĩnh vực</strong>${barChart(Object.entries(a.categoryCounts).map(([label,value])=>({label:categoryName(label),value})))}</div><div class="ai-card"><strong>Tiến độ học tập</strong>${barChart(Object.entries(a.progressBuckets).map(([label,value])=>({label,value})))}</div></div><h3>Top khóa học</h3>${a.topCourses.map(c=>`<div class="skill-mini"><strong>${escapeHtml(c.title)}</strong><span>${c.students} HV • ${c.avgProgress}% TB</span></div>`).join("")}`;}catch(e){toast(e.message,"error")}}
async function loadAIWeights(){try{const data=await api("/api/admin/ai-weights");const w=data.rawWeights;$("adminCenterContent").innerHTML=`<h3>Cấu hình trọng số AI Recommendation</h3><p>Admin có thể chỉnh trọng số để giải thích thuật toán khi bảo vệ.</p><div class="form-grid">${Object.keys(w).map(k=>`<label>${k}<input id="w_${k}" type="number" step="0.01" value="${w[k]}"></label>`).join("")}</div><button class="btn primary" onclick="saveAIWeights()">Lưu trọng số AI</button>`;}catch(e){toast(e.message,"error")}}
async function saveAIWeights(){try{const body={};["semantic","category","level","rating","popularity","skillMatch"].forEach(k=>body[k]=Number($(`w_${k}`).value));await api("/api/admin/ai-weights",{method:"PUT",body:JSON.stringify(body)});toast("Đã lưu trọng số AI");loadAIWeights();}catch(e){toast(e.message,"error")}}
async function loadRecHistoryAdmin(){try{const data=await api("/api/admin/recommendation-history");$("adminCenterContent").innerHTML=`<h3>Lịch sử AI gợi ý</h3><div class="kpi-grid">${kpiCard("Tổng lượt đề xuất",data.stats.totalSuggested,"Top 5 mỗi lần")}${kpiCard("Đã đăng ký theo gợi ý",data.stats.accepted,"Dựa trên enrollment")}${kpiCard("Tỷ lệ thành công",data.stats.acceptanceRate+"%","AI acceptance")}</div>${data.history.map(h=>`<div class="ai-card"><strong>${escapeHtml(h.userName)} • ${escapeHtml(h.source)} • ${escapeHtml(h.createdAt)}</strong>${h.items.map(i=>`<div class="skill-mini"><span>${escapeHtml(i.courseTitle)}</span><b>${i.score}/100</b></div>`).join("")}</div>`).join("")||"<p>Chưa có lịch sử.</p>"}`;}catch(e){toast(e.message,"error")}}
async function loadAuditLogs(){try{const data=await api("/api/admin/audit");$("adminCenterContent").innerHTML=`<h3>Nhật ký hệ thống</h3>${data.auditLogs.map(a=>`<div class="audit-row"><strong>${escapeHtml(a.action)}</strong><span>${escapeHtml(a.actorName)}</span><small>${escapeHtml(a.target)} • ${escapeHtml(a.time)}</small></div>`).join("")}`;}catch(e){toast(e.message,"error")}}
async function loadSettings(){try{const data=await api("/api/admin/settings");const s=data.settings;$("adminCenterContent").innerHTML=`<h3>Cài đặt hệ thống</h3><div class="form-grid"><label>Tên nền tảng<input id="setPlatform" value="${escapeHtml(s.platformName||'')}"></label><label>Học kỳ/Năm<input id="setSemester" value="${escapeHtml(s.semester||'')}"></label><label>Đơn vị cấp chứng chỉ<input id="setIssuer" value="${escapeHtml(s.certificateIssuer||'')}"></label><label>Bảo trì<select id="setMaintenance"><option value="false">Tắt</option><option value="true">Bật</option></select></label></div><button class="btn primary" onclick="saveSettings()">Lưu cài đặt</button>`;$("setMaintenance").value=String(!!s.maintenanceMode);}catch(e){toast(e.message,"error")}}
async function saveSettings(){try{await api("/api/admin/settings",{method:"PUT",body:JSON.stringify({platformName:$("setPlatform").value,semester:$("setSemester").value,certificateIssuer:$("setIssuer").value,maintenanceMode:$("setMaintenance").value==="true"})});toast("Đã lưu cài đặt hệ thống");loadSettings();}catch(e){toast(e.message,"error")}}
function exportCSV(type){if(!needLogin())return;window.open(`/api/admin/export/${type}.csv`,"_blank")}

function bind(id,event,handler){$(id)?.addEventListener(event,handler)}
document.querySelectorAll(".nav").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.page)));
document.querySelectorAll(".prompt").forEach(b=>b.addEventListener("click",()=>sendAssistant(b.textContent)));
document.querySelectorAll(".demo-account").forEach(b=>b.addEventListener("click",()=>{ $("loginEmailInput").value=b.dataset.email; $("loginPasswordInput").value="123456"; login(b.dataset.email,"123456"); }));
bind("showLogin","click",()=>switchAuthTab("login")); bind("showRegister","click",()=>switchAuthTab("register")); bind("loginSubmit","click",()=>login()); bind("registerSubmit","click",register); bind("logoutBtn","click",logout); bind("backToAuth","click",showAuth); bind("notificationBtn","click",openNotifications);
bind("sendBtn","click",()=>sendAssistant()); bind("chatInput","keydown",e=>{if(e.key==="Enter")sendAssistant()}); bind("clearChat","click",()=>{$("chatBox").innerHTML='<div class="msg bot">Chat đã được xóa. Bạn muốn AI hỗ trợ gì?</div>';$("aiStructured").innerHTML="Chưa có yêu cầu nào.";});
bind("finishOnboarding","click",finishOnboarding); bind("loadCourses","click",loadCourses); bind("saveProfile","click",saveProfile); bind("loadAnalysis","click",loadAnalysis); bind("loadRecommendationHistory","click",loadRecommendationHistory); bind("createEntryQuiz","click",createEntryQuiz); bind("submitEntryQuiz","click",submitEntryQuiz); bind("saveAIPlan","click",saveAIPlan); bind("saveRealAIPlan","click",saveRealAIPlan); bind("loadAIPlan","click",loadAIPlan); bind("loadLearning","click",loadLearning); bind("evaluateEssay","click",evaluateEssay); bind("loadTeacherStudio","click",loadTeacherStudio);
bind("loadAdminCenterUsers","click",loadAdminCenterUsers); bind("loadAdminCenterCourses","click",loadAdminCenterCourses); bind("loadSmartReport","click",loadSmartReport); bind("loadAuditLogs","click",loadAuditLogs); bind("loadSettings","click",loadSettings); bind("loadAnalytics","click",loadAnalytics); bind("loadAIWeights","click",loadAIWeights); bind("loadRecHistoryAdmin","click",loadRecHistoryAdmin); bind("exportUsers","click",()=>exportCSV("users")); bind("exportCourses","click",()=>exportCSV("courses")); bind("closeModal","click",()=>$("modal").classList.add("hidden"));
$("modal")?.addEventListener("click",e=>{if(e.target.id==="modal")$("modal").classList.add("hidden")});
updateUserUI();
if(user){fillProfile();loadCourses();showPage("dashboard");}else showAuth();
