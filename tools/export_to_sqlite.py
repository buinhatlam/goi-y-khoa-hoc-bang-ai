"""Export data/db.json sang SQLite để demo nâng cấp database.
Chạy: python tools/export_to_sqlite.py
File xuất ra: data/skillpath.sqlite
"""
import json, sqlite3
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
DB_JSON=BASE/'data'/'db.json'
DB_SQLITE=BASE/'data'/'skillpath.sqlite'

def main():
    data=json.loads(DB_JSON.read_text(encoding='utf-8'))
    conn=sqlite3.connect(DB_SQLITE)
    cur=conn.cursor()
    for table in ['users','courses','enrollments','aiPlans','entryQuizzes','recommendationHistory','notifications','auditLogs']:
        cur.execute(f'DROP TABLE IF EXISTS {table}')
        cur.execute(f'CREATE TABLE {table} (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        for i,row in enumerate(data.get(table, [])):
            rid=str(row.get('id') or f'{table}_{i+1}')
            cur.execute(f'INSERT OR REPLACE INTO {table}(id,payload) VALUES(?,?)',(rid,json.dumps(row,ensure_ascii=False)))
    cur.execute('DROP TABLE IF EXISTS systemSettings')
    cur.execute('CREATE TABLE systemSettings (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    cur.execute('INSERT OR REPLACE INTO systemSettings(id,payload) VALUES(?,?)',('settings',json.dumps(data.get('systemSettings',{}),ensure_ascii=False)))
    conn.commit(); conn.close()
    print(f'Đã xuất SQLite: {DB_SQLITE}')

if __name__=='__main__':
    main()
