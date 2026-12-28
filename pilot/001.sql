CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(
 id INTEGER PRIMARY KEY, canonical TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL, body TEXT NOT NULL, analysis TEXT NOT NULL DEFAULT '{}',
 discovered TEXT NOT NULL, seen TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'Discovered',
 notes TEXT DEFAULT '', followup TEXT DEFAULT '', interview TEXT DEFAULT '', submitted TEXT, blocked INTEGER DEFAULT 0,
 confirmation TEXT DEFAULT '', version TEXT DEFAULT '', failure TEXT DEFAULT '', answers TEXT DEFAULT '{}');
CREATE INDEX IF NOT EXISTS similar ON jobs(fingerprint);
CREATE TABLE IF NOT EXISTS origins(source TEXT, external TEXT, job INTEGER REFERENCES jobs, original TEXT, seen TEXT, active INTEGER DEFAULT 1, PRIMARY KEY(source,external));
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,job INTEGER REFERENCES jobs,at TEXT,status TEXT,detail TEXT);
CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY,at TEXT,category TEXT,message TEXT);
CREATE TABLE IF NOT EXISTS health(source TEXT PRIMARY KEY,checked TEXT,success TEXT,found INTEGER,error TEXT,next_run REAL);
CREATE TABLE IF NOT EXISTS mail(uid TEXT PRIMARY KEY,thread TEXT,at TEXT,subject TEXT,kind TEXT,dates TEXT,draft TEXT,job INTEGER REFERENCES jobs,review INTEGER,excerpt TEXT);
CREATE TABLE IF NOT EXISTS runtime(key TEXT PRIMARY KEY,value TEXT);
PRAGMA user_version=1;
