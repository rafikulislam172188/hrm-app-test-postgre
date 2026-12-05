"""International HRM - Streamlit + SQLite (default) or PostgreSQL (set DATABASE_URL)
Run: pip install -r requirements.txt && streamlit run hrm_app.py
"""
import json, sqlite3, hashlib, io, html, calendar, hmac, re, os, base64
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, available_timezones
import pandas as pd
import streamlit as st

DB = "hrm.db"
CODE = {"Present": "P", "Absent": "A", "Leave": "L", "Return": "R", "Off": "O"}
REV = {v: k for k, v in CODE.items()}
LBL = {"P": "🟢 P", "A": "🔴 A", "L": "🟡 L", "R": "🔵 R", "O": "⚪ O"}


def _dmy(fn):
    def w(*a, **k):
        k.setdefault("format", "DD/MM/YYYY")
        k.setdefault("min_value", date(1900, 1, 1))       # calendar: 1900 ... 2050 everywhere
        k.setdefault("max_value", date(2050, 12, 31))
        try:
            return fn(*a, **k)
        except TypeError:
            k.pop("format", None)
            return fn(*a, **k)
    return w


def _unwrap(f):
    # ageo jome thaka wrapper-er stor khule asol function ber kore
    for _ in range(5000):
        if getattr(f, "__name__", "") == "w" and getattr(f, "__closure__", None):
            try:
                f = f.__closure__[0].cell_contents
                continue
            except Exception:
                break
        break
    return f


try:
    from streamlit.delta_generator import DeltaGenerator
    DeltaGenerator.date_input = _dmy(_unwrap(DeltaGenerator.date_input))
except Exception:
    pass
try:
    st.date_input = _dmy(_unwrap(st.date_input))
except Exception:
    pass
_ICON_B64 = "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"
try:                                                   # browser-tab / window icon (the helmet-shield picture is stored inside this file)
    import base64 as _b64
    from PIL import Image as _PI
    _ic = _PI.open(io.BytesIO(_b64.b64decode(_ICON_B64)))
except Exception:
    _ic = "🏢"
st.set_page_config(page_title="HRM", page_icon=_ic, layout="wide")
st.markdown("""<style>
.stApp{background:#eef5ef;color:#1b2b22}
.stApp h1,.stApp h2,.stApp h3{color:#1b2b22}
[data-testid="stSidebar"]{background:#14472f;width:205px !important;min-width:205px !important;z-index:1000000 !important}
[data-testid="stSidebar"] > div:first-child{width:205px !important}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"],[data-testid="stSidebar"] section{padding-left:.6rem;padding-right:.6rem}
[data-testid="stSidebar"] *{color:#e8f5ec !important}
[data-testid="stSidebar"] .stButton button{background:transparent;border:1px solid #6fae8a}
.card{background:#fff;color:#1b2b22;border-radius:14px;padding:16px 18px;box-shadow:0 2px 10px rgba(20,71,47,.08)}
.kpi{display:flex;align-items:center;gap:14px;min-height:92px;box-sizing:border-box}
.kpi .ic{font-size:24px;width:46px;height:46px;border-radius:12px;display:flex;align-items:center;justify-content:center}
.kpi .lb{font-size:13px;color:#6b7c72}
.kpi .v{font-size:28px;font-weight:700}
.ttl{font-weight:600;font-size:16px;margin-bottom:10px}
.row{display:flex;align-items:center;gap:18px}
.donut{width:130px;height:130px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.donut div{width:84px;height:84px;border-radius:50%;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;font-size:12px;color:#6b7c72}
.donut b{font-size:24px;color:#1b2b22}
.leg{font-size:13px;line-height:2;flex:1}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px}
.ci{display:flex;align-items:center;gap:12px;padding:8px 0;border-bottom:1px solid #eef2ee}
.av{width:36px;height:36px;border-radius:50%;background:#2e7d4f;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:600}
.badge{margin-left:auto;background:#e3f4e8;color:#2e7d4f;padding:2px 12px;border-radius:8px;font-size:12px}
.bars{display:flex;align-items:flex-end;gap:12px;height:130px;margin-top:8px}
.bars div{flex:1;height:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;font-size:11px;font-weight:700;color:#ff2e93}
.bars span{width:70%;background:#2e7d4f;border-radius:4px 4px 0 0;display:block}
[data-baseweb="select"]>div{background:#eaf5ee;border:1.5px solid #2e7d4f}
[data-baseweb="tag"]{background-color:#2e7d4f !important;color:#fff !important}
.stButton>button:hover,[data-testid="stDownloadButton"] button:hover,[data-testid="stFormSubmitButton"] button:hover{background:#ff2e93 !important;color:#fff !important;border-color:#ff2e93 !important}
[role="option"]:hover,li[role="option"]:hover{background:#ff7ab8 !important;color:#fff !important}
[data-testid="stSidebar"] label:hover{background:rgba(255,46,147,.40) !important;border-radius:8px}
[data-testid="stTabs"] button:hover,[data-testid="stExpander"] summary:hover{color:#ff2e93 !important}
/* hover everywhere: pink highlight AND the text stays readable (text inside nested p/span/div is forced too) */
.stButton>button:hover,[data-testid="stDownloadButton"] button:hover,[data-testid="stFormSubmitButton"] button:hover,[data-testid="stPopover"] button:hover,
button[data-testid^="stBaseButton"]:hover{background:#ff2e93 !important;border-color:#ff2e93 !important;color:#fff !important}
.stButton>button:hover *,[data-testid="stDownloadButton"] button:hover *,[data-testid="stFormSubmitButton"] button:hover *,[data-testid="stPopover"] button:hover *,
button[data-testid^="stBaseButton"]:hover *{color:#fff !important;fill:#fff !important}
[role="option"]:hover,li[role="option"]:hover,[data-baseweb="menu"] li:hover{background:#ff2e93 !important;color:#fff !important}
[role="option"]:hover *,[data-baseweb="menu"] li:hover *{color:#fff !important;font-weight:700}
[data-testid="stSidebar"] label:hover{background:rgba(255,46,147,.65) !important;border-radius:8px}
[data-testid="stSidebar"] label:hover *,[data-testid="stSidebar"] summary:hover *,[data-testid="stSidebar"] .stButton button:hover *{color:#fff !important}
[data-testid="stSidebar"] summary:hover,[data-testid="stSidebar"] .stButton button:hover{background:rgba(255,46,147,.65) !important}
[data-testid="stTabs"] button:hover{background:#ffe3f1 !important}
[data-testid="stTabs"] button:hover *,[data-testid="stExpander"] summary:hover *{color:#ff2e93 !important;font-weight:700}
[data-testid="stExpander"] summary:hover{background:#ffe3f1 !important;border-radius:8px}
[data-testid="stMain"] [data-testid="stCheckbox"] label:hover,[data-testid="stMain"] [data-testid="stRadio"] label:hover,[data-testid="stMain"] [data-testid="stToggle"] label:hover{background:#ffe3f1;border-radius:8px}
[data-baseweb="select"]>div:hover,[data-baseweb="input"]:hover,[data-baseweb="base-input"]:hover,[data-baseweb="textarea"]:hover{border-color:#ff2e93 !important}
.pt tr:not(.t):hover td,.kf tbody tr:hover td{background:#ffe3f1 !important}
a:hover{color:#ff2e93 !important}
.st-key-logout button:hover{background:linear-gradient(135deg,#f43f5e,#be123c) !important;border-color:transparent !important}
</style>""", unsafe_allow_html=True)
_COL = {"co": "#1f3a5f", "sec": "#e67e22", "spn": "#7d3c98", "lab": "#117a8b", "pay": "#2ea05a", "st": "#b7950b", "dt": "#64748b", "pm": "#c0392b", "tm": "#ff6347"}
# each coloured frame is preceded by an invisible marker (<span class="cb cb-co">); CSS colours the frame that follows it
_css = '[data-testid="stElementContainer"]:has(.cb){display:none}.element-container:has(.cb){display:none}'
for _k, _c in _COL.items():
    for _w in ('[data-testid="stElementContainer"]', ".element-container"):
        _s = f"{_w}:has(.cb-{_k}) + {_w}"
        _css += (f'{_s}{{background:{_c};border-radius:14px;padding:10px 12px 12px;box-shadow:0 2px 6px rgba(0,0,0,.14)}}'
                 f'{_s} label p{{color:#fff !important;font-weight:700;font-size:12px;text-transform:uppercase;letter-spacing:.04em}}'
                 f'{_s} [data-baseweb="tag"]{{background-color:{_c} !important;color:#fff !important}}')
_css += ('.st-key-dashh{margin-top:-3.6rem}.st-key-dashh h2,.st-key-dashh h1{padding-bottom:.2rem !important}.st-key-dashf{margin-bottom:-.6rem}'
         '[data-testid="stElementContainer"]:has(.cb-tm) + [data-testid="stElementContainer"],.element-container:has(.cb-tm) + .element-container{padding:2px 6px 3px !important;border-radius:8px !important;min-height:52px !important;box-sizing:border-box;display:flex;flex-direction:column;justify-content:center}'
         '.st-key-dashf [data-testid="stWidgetLabel"]{min-height:0 !important;margin-bottom:0 !important}'
         '.st-key-dashf label p{font-size:9px !important;margin:0 !important}'
         '.st-key-dashf [data-baseweb="select"]>div,.st-key-dashf [data-baseweb="input"]{min-height:28px !important}'
         '.st-key-dashf [data-baseweb="select"] *,.st-key-dashf input{font-size:13px !important;font-weight:700 !important}.st-key-dashf [data-testid="stCheckbox"] label:hover,.st-key-dashf [data-testid="stCheckbox"] label:hover *{background:transparent !important;color:#fff !important}.st-key-dashf [data-testid="stCheckbox"] label p{font-size:11px !important}'
         '.st-key-dashf [data-testid="stCheckbox"]{margin:0 !important;min-height:0 !important}')
st.markdown("<style>" + _css + "</style>", unsafe_allow_html=True)


def _db_url():
    u = os.environ.get("DATABASE_URL", "")
    if not u:
        try:
            u = str(st.secrets.get("DATABASE_URL", ""))
        except Exception:
            u = ""
    return u


DBURL = _db_url()
PG = DBURL.startswith("postgres")
_QC = {}   # SELECT results inside ONE script run; any write clears it


@st.cache_resource(show_spinner=False)
def _pool(url):
    import numpy as np
    from psycopg2.extensions import AsIs, register_adapter
    from psycopg2.pool import ThreadedConnectionPool
    for t_ in (np.int64, np.int32, np.bool_):
        register_adapter(t_, AsIs)
    return ThreadedConnectionPool(1, 8, url)


def _clean(p):
    """numpy numbers -> Python numbers, NaN -> NULL (both databases)."""
    out = []
    for v in p:
        if hasattr(v, "item") and not isinstance(v, (str, bytes)):
            v = v.item()
        if isinstance(v, float) and v != v:
            v = None
        out.append(v)
    return tuple(out)


def _pg_sql(sql):
    """SQLite style (?) -> PostgreSQL style (%s); CREATE / ALTER types translated."""
    if sql.lstrip().upper().startswith(("CREATE", "ALTER")):
        sql = sql.replace("INTEGER PRIMARY KEY", "SERIAL PRIMARY KEY").replace(" REAL", " DOUBLE PRECISION")
        sql = sql.replace("ADD COLUMN ", "ADD COLUMN IF NOT EXISTS ")
    if sql.lstrip().upper().startswith(("SELECT", "WITH")):          # PostgreSQL lower-cases unquoted aliases: keep "AS Company" etc. as written
        sql = re.sub(r'(?i:\bAS)\s+([A-Z][A-Za-z0-9_]*[a-z][A-Za-z0-9_]*)\b(?!")', lambda m_: 'AS "%s"' % m_.group(1), sql)
    return sql.replace("%", "%%").replace("?", "%s")


def _run_pg(sql, p, fetch):
    import psycopg2
    pool = _pool(DBURL)
    for attempt in (0, 1):
        conn = pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(_pg_sql(sql), p)
                cols = [d[0] for d in cur.description] if fetch else None
                rows = cur.fetchall() if fetch else None
            conn.commit()
            pool.putconn(conn)
            return pd.DataFrame(rows, columns=cols) if fetch else None
        except (psycopg2.OperationalError, psycopg2.InterfaceError):   # stale / sleeping connection: retry once
            pool.putconn(conn, close=True)
            if attempt:
                raise
        except Exception:
            conn.rollback()
            pool.putconn(conn)
            raise


def _run(sql, p, fetch):
    p = _clean(p)
    if PG:
        return _run_pg(sql, p, fetch)
    with sqlite3.connect(DB, timeout=30) as c:
        c.execute("PRAGMA foreign_keys=ON")
        cur = c.execute(sql, p)
        if fetch:
            return pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
        c.commit()


_RO = {"E": True, "D": True}   # write permission of the CURRENT menu page (set after the menu is chosen)


def _guard(sql):
    """Stop a write when this user has no Edit / Delete permission on the current menu."""
    u = sql.lstrip().upper()
    if "INTO SETTINGS" in u:
        return
    if (u.startswith(("INSERT", "UPDATE")) and not _RO["E"]) or (u.startswith("DELETE") and not _RO["D"]):
        st.error("🔒 You do not have permission for this action on this menu (Edit / Delete is switched off for your user). "
                 "Ask the Admin.")
        st.stop()


# ---------------- Lock date + audit log (every save / change / delete is recorded with the user name)
_LOCK_T = {"attendance": ("day",), "adjustments": ("day",), "costs": ("day",), "transfers": ("day",),
           "leaves": ("start", '"end"'), "holidays": ("from_day", "to_day")}
_DRE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TRE = re.compile(r"\s*(INSERT\s+(?:OR\s+\w+\s+)?INTO|UPDATE|DELETE\s+FROM)\s+\"?([A-Za-z_]+)", re.I)


def _tbl_of(sql):
    m = _TRE.match(sql)
    return (m.group(1).split()[0].upper(), m.group(2).lower()) if m else (None, None)


def _who():
    return st.session_state.get("user") if hasattr(st.session_state, "get") else None


def _lock_date():
    try:
        r = _run("SELECT v FROM settings WHERE k='lock_date'", (), True)
        return str(r.iloc[0, 0]).strip() if len(r) and r.iloc[0, 0] else ""
    except Exception:
        return ""


def _stop_locked(ld):
    st.error(f"🔒 Dates up to {ld} are LOCKED by the Admin - nobody can add, change or delete records on or before that date. "
             "Ask the Admin to move or remove the lock date (navigation bar, left).")
    st.stop()


def _pre_write(sql, p):
    """Before a save: enforce the lock date and remember the old row(s) for the audit log. Returns the audit context."""
    try:
        act, t = _tbl_of(sql)
        if not t or t == "audit_log" or not _who():
            return None
        ld = "" if (st.session_state.get("role") == "Admin" or st.session_state.get("_lockok")) else (_lock_date() if t in _LOCK_T else "")
        old, p = None, tuple(p)
        if act in ("UPDATE", "DELETE") and t not in ("settings", "users"):
            m = re.search(r"\bWHERE\b(.*)$", sql, re.I | re.S)
            if m:
                k = m.group(1).count("?")
                old = _run(f"SELECT * FROM {t} WHERE{m.group(1)}", p[len(p) - k:] if k else (), True)
        if ld:
            isd = lambda x: isinstance(x, str) and bool(_DRE.match(x)) and x <= ld
            if act == "INSERT":
                bad = any(isd(x) for x in p)
            else:
                cols = [c.strip('"') for c in _LOCK_T[t]]
                bad = old is not None and any(isd(v) for c in cols if c in old.columns for v in old[c])
                if not bad and act == "UPDATE":        # the new values written by the UPDATE (before the WHERE part)
                    nw = sql.upper().rsplit("WHERE", 1)[-1].count("?") if "WHERE" in sql.upper() else 0
                    bad = any(isd(x) for x in p[:len(p) - nw])
            if bad:
                _stop_locked(ld)
        return (act, t, sql, p, old)
    except Exception as ex:                      # never break real work because of the checks themselves
        if type(ex).__name__ in ("StopException", "RerunException"):
            raise
        return None


def _emp_label(eid):
    try:
        r = _run("SELECT code, name FROM employees WHERE id=?", (int(eid),), True)
        return f"{r.code[0]} {r['name'][0]}" if len(r) else ""
    except Exception:
        return ""


def _short(v):
    if v is None or (isinstance(v, float) and v != v):
        return None
    t = str(v)
    return t if len(t) <= 40 else t[:37] + "..."


def _pairs(cols, vals):
    return ", ".join(f"{c}={_short(v)}" for c, v in zip(cols, vals) if _short(v) not in (None, ""))


def _audit_raw(usr, action, tbl, detail):
    try:
        ts = datetime.now(ZoneInfo(DEFAULTS["timezone"] if not _tz_ok() else _tz_ok())).strftime("%Y-%m-%d %H:%M:%S")
        _run("INSERT INTO audit_log(ts, usr, action, tbl, detail) VALUES(?,?,?,?,?)", (ts, usr or "?", action, tbl, str(detail)[:900]), False)
    except Exception:
        pass


def _act(action, detail="", tbl="", once=None):
    """Record one user action (opened a menu, created a salary sheet, printed / downloaded...). once = key: only once per session."""
    try:
        if once is not None:
            seen = st.session_state.setdefault("_act_seen", set())
            if once in seen:
                return
            seen.add(once)
        _audit_raw(_who(), action, tbl, detail)
    except Exception:
        pass


def _tz_ok():
    try:
        r = _run("SELECT v FROM settings WHERE k='timezone'", (), True)
        return str(r.iloc[0, 0]) if len(r) else ""
    except Exception:
        return ""


def _post_write(ctx):
    if not ctx:
        return
    try:
        act, t, sql, p, old = ctx
        if t == "settings":
            k_ = str(p[0]) if p else ""
            v_ = "(logo image)" if k_ == "logo_b64" else _short(p[1] if len(p) > 1 else "")
            _audit_raw(_who(), "Settings", t, f"{k_} = {v_}")
            return
        if t == "users":
            _audit_raw(_who(), act.title(), t, f"user {p[0] if act == 'INSERT' and p else (p[-1] if p else '')} (password / access data hidden)")
            return
        emp, det = "", ""
        if act == "INSERT":
            m = re.search(r"INTO\s+\"?\w+\"?\s*\(([^)]*)\)", sql, re.I)
            cols = [c.strip().strip('"') for c in m.group(1).split(",")] if m else []
            if len(cols) == len(p):
                det = _pairs(cols, p)
                if "emp_id" in cols:
                    emp = _emp_label(p[cols.index("emp_id")])
        else:
            if old is not None and len(old):
                r0 = old.iloc[0]
                det = f"{len(old)} row(s): " + _pairs(list(old.columns), list(r0))
                if "emp_id" in old.columns:
                    emp = _emp_label(r0["emp_id"])
                elif t == "employees":
                    emp = f"{r0.get('code', '')} {r0.get('name', '')}"
            if act == "UPDATE":
                m = re.search(r"\bSET\b(.*?)\bWHERE\b", sql, re.I | re.S)
                sc = re.findall(r"\"?([A-Za-z_]+)\"?\s*=\s*(?:\?|COALESCE|excluded)", m.group(1)) if m else []
                nv = p[:len(sc)]
                if sc and len(nv) == len(sc):
                    det = "NEW: " + _pairs(sc, nv) + " | OLD: " + det
        _audit_raw(_who(), act.title(), t, (f"[{emp}] " if emp.strip() else "") + det)
    except Exception:
        pass


def _post_many(sql, rows):
    try:
        act, t = _tbl_of(sql)
        if not t or t == "audit_log" or not _who():
            return
        m = re.search(r"INTO\s+\"?\w+\"?\s*\(([^)]*)\)", sql, re.I)
        cols = [c.strip().strip('"') for c in m.group(1).split(",")] if m else []
        r0 = rows[0] if rows else ()
        dts = sorted(x for r in rows for x in r if isinstance(x, str) and _DRE.match(x))
        rng = f" | dates {dts[0]} to {dts[-1]}" if dts else ""
        _audit_raw(_who(), (act or "Save").title() + " (bulk)", t, f"{len(rows)} row(s){rng} | first: " + (_pairs(cols, r0) if len(cols) == len(r0) else ""))
    except Exception:
        pass


def _lock_many(sql, rows):
    try:
        act, t = _tbl_of(sql)
        if act != "INSERT" or t not in _LOCK_T or not _who() or st.session_state.get("role") == "Admin" or st.session_state.get("_lockok"):
            return
        ld = _lock_date()
        if ld and any(isinstance(x, str) and _DRE.match(x) and x <= ld for r in rows for x in r):
            _stop_locked(ld)
    except Exception as ex:
        if type(ex).__name__ in ("StopException", "RerunException"):
            raise



def q(sql, p=(), fetch=True):
    key = None
    if fetch:
        try:
            key = (sql, tuple(p))
            hash(key)
        except TypeError:
            key = None
        if key is not None and key in _QC:
            return _QC[key].copy()
    else:
        _guard(sql)
        ctx = _pre_write(sql, p)
        _QC.clear()
    df = _run(sql, p, fetch)
    if fetch and key is not None:
        _QC[key] = df.copy()
    if not fetch:
        _post_write(ctx)
    return df


def q_many(sql, rows):
    """One statement for many rows in ONE transaction (fast, also on a remote database)."""
    if not rows:
        return
    _guard(sql)
    rows = [_clean(r) for r in rows]
    _lock_many(sql, rows)
    _QC.clear()
    if PG:
        from psycopg2.extras import execute_batch
        pool = _pool(DBURL)
        conn = pool.getconn()
        try:
            with conn.cursor() as cur:
                execute_batch(cur, _pg_sql(sql), rows, page_size=500)
            conn.commit()
            pool.putconn(conn)
        except Exception:
            conn.rollback()
            pool.putconn(conn)
            raise
    else:
        with sqlite3.connect(DB, timeout=30) as c:
            c.execute("PRAGMA foreign_keys=ON")
            c.executemany(sql, rows)
            c.commit()
    _post_many(sql, rows)


def pw(p):
    return hashlib.sha256(("hrm$" + p).encode()).hexdigest()


def _inc_since():
    """Locked automatically on first use (today): workers who had ALREADY completed the years by then never get the automatic increase."""
    v = str(S("inc_from") or "").strip()
    if not v:
        v = str(today())
        q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", ("inc_from", v), fetch=False)
    try:
        return date.fromisoformat(v[:10])
    except ValueError:
        return None


def rate_steps(join, d, ny, rep, since="x"):
    """Increments due on day d: one per completed `ny` years of service (rep) or just one.
    Workers who had ALREADY completed `ny` years on the cut-off date `since` (Settings) get no automatic increase;
    workers who complete their years after that date get it."""
    if ny <= 0 or not join:
        return 0
    try:
        jd = date.fromisoformat(str(join)[:10])
    except ValueError:
        return 0
    y = d.year - jd.year - ((d.month, d.day) < (jd.month, jd.day))
    k_max = 0 if y < ny else (y // ny if rep else 1)
    if since == "x":
        since = _inc_since()
    if since and k_max:
        ys = since.year - jd.year - ((since.month, since.day) < (jd.month, jd.day))   # service completed on the cut-off date
        if ys >= ny:                      # already completed the years before the cut-off: no automatic increase
            return 0
    return k_max


def eff_rate(rate, join, d):
    """Monthly basic in force on day d = base basic + the service increments."""
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return rate + float(S("inc_amount")) * rate_steps(join, d, int(float(S("inc_years"))), S("inc_repeat") == "Yes")


def ot_rate_of(rate, pay_type, ot_rate, ref, join=None):
    """OT rate/hour = the employee's own OT rate. 0 (or blank) = he gets no OT."""
    return round(ot_rate, 2) if ot_rate and ot_rate > 0 else 0.0


def hol_rate(hol, day, cid, sid, kid):
    """None = not a special holiday for this company/section/kofil; else its rate per hour (0 = use the OT rate)."""
    for h in hol.itertuples():
        if (h.from_day <= day <= h.to_day and (pd.isna(h.company_id) or h.company_id == cid)
                and (pd.isna(h.dept_id) or h.dept_id == sid) and (pd.isna(h.sponsor_id) or h.sponsor_id == kid)):
            return float(h.rate or 0)
    return None


def eosb(r, upto):
    """End-of-service: half month wage/yr for first 5 yrs, one month wage/yr after (Saudi labour law style)."""
    yrs = max((upto - datetime.strptime(r.join_date, "%Y-%m-%d").date()).days / 365.25, 0)
    wage = eff_rate(r.rate, r.join_date, upto) if r.pay_type == "Monthly" else r.rate * float(S("std_hours")) * float(S("work_days"))
    return round(yrs, 2), round(wage, 2), round(wage / 2 * min(yrs, 5) + wage * max(yrs - 5, 0), 2)


def payslip_pdf(r, d1, d2):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=A4)
    y = 800
    c.setFont("Helvetica-Bold", 16); c.drawString(50, y, f"{S('company')} - PAYSLIP"); y -= 25
    c.setFont("Helvetica", 11); c.drawString(50, y, f"Period: {d1} to {d2}"); y -= 30
    money = {"Monthly Basic", "Monthly Basic Rate", "Hr Rate", "OT Rate", "Basic", "Food", "Special Allow", "Other Allow", "OT Pay", "Wknd OT", "Hol Pay", "Ex.hrs Pay", "Allowances", "Bonus", "Advance", "Absent Ded", "Ab. Ded", "Sp. Allow", "Deduction", "Net"}
    for k in r.index:
        if k in ("Invoice", "Bank", "Cash"):
            continue
        c.setFont("Helvetica-Bold" if k == "Net" else "Helvetica", 11)
        c.drawString(50, y, k)
        c.drawString(250, y, f"{maybe_dmy(r[k])}" + (f" {S('currency')}" if k in money else ""))
        y -= 18
    c.drawString(50, y - 20, "Employee signature: ____________        HR signature: ____________")
    c.save()
    return b.getvalue()


TRF_SEL = """SELECT t.id, t.day, e.code, e.name, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no,
    fc.name AS from_company, fd.name AS from_section, fs.name AS from_kofil, tc.name AS company, td.name AS section,
    ts.name AS sponsor, e.labour_type, e.pay_type, t.note FROM transfers t JOIN employees e ON e.id=t.emp_id """
TRF_J = """LEFT JOIN companies fc ON fc.id=t.from_company LEFT JOIN departments fd ON fd.id=t.from_dept
    LEFT JOIN sponsors fs ON fs.id=t.from_sponsor LEFT JOIN companies tc ON tc.id=t.to_company
    LEFT JOIN departments td ON td.id=t.to_dept LEFT JOIN sponsors ts ON ts.id=t.to_sponsor"""
TRF_SQL = TRF_SEL + TRF_J + " WHERE t.day BETWEEN ? AND ? ORDER BY t.day DESC, e.code"


def trf_df(d1, d2, flt=()):
    df = apply_f(q(TRF_SQL, (d1, d2)), *flt)
    return df.rename(columns={"company": "to_company", "section": "to_section", "sponsor": "to_kofil"})


def do_transfer(r, co, dp, sp, day, note, upd):
    """Move one employee to a new company / section / kofil (None = unchanged) and keep the history."""
    nn = lambda v: None if pd.isna(v) else int(v)
    cur = (nn(r.company_id), nn(r.dept_id), nn(r.sponsor_id))
    new = (co if co is not None else cur[0], dp if dp is not None else cur[1], sp if sp is not None else cur[2])
    # freeze the OLD place on every earlier attendance row that has no place saved, so history never follows the employee
    q("UPDATE attendance SET company_id=COALESCE(company_id,?), dept_id=COALESCE(dept_id,?), sponsor_id=COALESCE(sponsor_id,?) "
      "WHERE emp_id=?", (*cur, int(r.id)), fetch=False)
    q("INSERT INTO transfers(emp_id,day,from_company,from_dept,from_sponsor,to_company,to_dept,to_sponsor,note) "
      "VALUES(?,?,?,?,?,?,?,?,?)", (int(r.id), str(day), *cur, *new, note), fetch=False)
    q("UPDATE employees SET company_id=?, dept_id=?, sponsor_id=? WHERE id=?", (*new, int(r.id)), fetch=False)
    if upd:
        sets = [(c_, v_) for c_, v_ in (("company_id", co), ("dept_id", dp), ("sponsor_id", sp)) if v_ is not None]
        if sets:
            q("UPDATE attendance SET " + ",".join(f"{c_}=?" for c_, _ in sets) + " WHERE emp_id=? AND day>=?",
              (*[v_ for _, v_ in sets], int(r.id), str(day)), fetch=False)


def _cv(v):
    """Blank / NaN -> None, else float."""
    try:
        return None if v is None or v == "" or pd.isna(v) else float(v)
    except (TypeError, ValueError):
        return None


def card_save(emp_id, cid, basic, food, ot, sp, bn, eff=None):
    """One rate card = this worker's own Basic / Food / OT rate / Special allow / Bonus (Yes / No) at ONE company. Blank = use the usual value.
    A card with every value blank is removed. eff = effective date (a transfer): the card it replaces is kept for the days BEFORE that date,
    so a worker who comes back to a company gets the new card only from the new date and old months stay as they were paid."""
    vals = [_cv(basic), _cv(food), _cv(ot), _cv(sp)]
    bn = bn if bn in ("Yes", "No") else None
    old = q("SELECT * FROM emp_rates WHERE emp_id=? AND company_id=?", (int(emp_id), int(cid)))
    blank = all(v is None for v in vals) and bn is None
    if eff and len(old):
        o = old.iloc[0]
        ofd = o.get("from_day")
        ofd = "" if ofd is None or (isinstance(ofd, float) and ofd != ofd) else str(ofd)
        same = [_cv(o["basic"]), _cv(o["food"]), _cv(o["ot_rate"]), _cv(o["special"]), o["bonus"] if o["bonus"] in ("Yes", "No") else None] == [*vals, bn]
        if same:
            return
        if ofd != str(eff):                  # keep the old card for the days before the effective date
            q("INSERT INTO emp_rate_hist(emp_id,company_id,from_day,until_day,basic,food,ot_rate,special,bonus) VALUES(?,?,?,?,?,?,?,?,?)",
              (int(emp_id), int(cid), ofd, str(eff), o["basic"] if o["basic"] == o["basic"] else None, o["food"] if o["food"] == o["food"] else None,
               o["ot_rate"] if o["ot_rate"] == o["ot_rate"] else None, o["special"] if o["special"] == o["special"] else None,
               o["bonus"] if isinstance(o["bonus"], str) else None), fetch=False)
    fd = str(eff) if (eff and len(old)) else ""
    if blank:
        q("DELETE FROM emp_rates WHERE emp_id=? AND company_id=?", (int(emp_id), int(cid)), fetch=False)
        return
    q("INSERT INTO emp_rates(emp_id,company_id,basic,food,ot_rate,special,bonus,from_day) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(emp_id, company_id) DO UPDATE SET "
      "basic=excluded.basic, food=excluded.food, ot_rate=excluded.ot_rate, special=excluded.special, bonus=excluded.bonus, from_day=CASE WHEN excluded.from_day='' THEN emp_rates.from_day ELSE excluded.from_day END",
      (int(emp_id), int(cid), *vals, bn, fd), fetch=False)


_CARD_CFG = {"Basic": st.column_config.NumberColumn("Basic", min_value=0.0, format="%.2f"),
             "Food": st.column_config.NumberColumn("Food", min_value=0.0, format="%.2f"),
             "OT Rate": st.column_config.NumberColumn("OT Rate", min_value=0.0, format="%.2f"),
             "Special Allow": st.column_config.NumberColumn("Special Allow", min_value=0.0, format="%.2f"),
             "Bonus": st.column_config.SelectboxColumn("Bonus", options=["", "Yes", "No"])}


def emp_history(r):
    """(timeline of joining/transfers, places worked from attendance) for one employee."""
    tr = q(TRF_SEL + TRF_J + " WHERE t.emp_id=? ORDER BY t.day, t.id", (int(r.id),))
    f0 = tr.iloc[0] if len(tr) else None
    ev = [{"Date": r.join_date, "Event": "Joined", "From": "-",
           "Company": (f0.from_company if f0 is not None else r.company) or "-",
           "Section": (f0.from_section if f0 is not None else r.section) or "-",
           "Kofil": (f0.from_kofil if f0 is not None else r.sponsor) or "-", "Note": ""}]
    for _, t in tr.iterrows():
        ev.append({"Date": t.day, "Event": "Transferred",
                   "From": f"{t.from_company or '-'} / {t.from_section or '-'} / {t.from_kofil or '-'}",
                   "Company": t.company or "-", "Section": t.section or "-", "Kofil": t.sponsor or "-", "Note": t.note or ""})
    wk = q("""SELECT COALESCE(c.name,c0.name,'-') AS company, COALESCE(d.name,d0.name,'-') AS section,
        COALESCE(sa.name,s0.name,'-') AS kofil, MIN(a.day) AS from_day, MAX(a.day) AS to_day,
        SUM(CASE WHEN a.status='Present' THEN 1 ELSE 0 END) AS present, SUM(CASE WHEN a.status='Leave' THEN 1 ELSE 0 END) AS leave,
        SUM(CASE WHEN a.status='Absent' THEN 1 ELSE 0 END) AS absent,
        SUM(COALESCE(a.hours,0)) AS normal_hrs, SUM(COALESCE(a.ot_hours,0)) AS ot_hrs
        FROM attendance a JOIN employees e ON e.id=a.emp_id
        LEFT JOIN companies c ON c.id=a.company_id LEFT JOIN companies c0 ON c0.id=e.company_id
        LEFT JOIN departments d ON d.id=a.dept_id LEFT JOIN departments d0 ON d0.id=e.dept_id
        LEFT JOIN sponsors sa ON sa.id=a.sponsor_id LEFT JOIN sponsors s0 ON s0.id=e.sponsor_id
        WHERE a.emp_id=? GROUP BY 1, 2, 3 ORDER BY from_day""", (int(r.id),))
    wk["normal_hrs"], wk["ot_hrs"] = wk.normal_hrs.astype(float).round(2), wk.ot_hrs.astype(float).round(2)
    wk["total_hrs"] = wk.normal_hrs + wk.ot_hrs
    return pd.DataFrame(ev), wk


def doc_pdf(title, hdr, sections, appr=()):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    b, sty = io.BytesIO(), getSampleStyleSheet()
    els = [Paragraph(f"<b>{S('company')} - {title}</b>", sty["Title"]), Paragraph(_arp(hdr), sty["Normal"]), Spacer(1, 8)]
    for h, d in sections:
        d = fmt_dates(d)
        data = [[str(c) for c in d.columns]] + [["" if pd.isna(v) else (f"{v:,.2f}" if isinstance(v, float) else str(v))[:34]
                                                  for v in row] for row in d.itertuples(index=False)]
        t = Table(data, repeatRows=1)
        t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(S("pdf_head_bg"))),
                               ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(S("pdf_head_fg"))), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey)]))
        els += [Paragraph(f"<b>{h}</b>", sty["Heading4"]), t, Spacer(1, 10)]
    lg = _logo()
    foot = lambda c, d: _draw_logo(c, landscape(A4)[0], landscape(A4)[1], 24, lg)
    els += [_sign_block(landscape(A4)[0] - 48, appr)]
    SimpleDocTemplate(b, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24 + (lg[2] + 4 if lg else 0),
                      bottomMargin=24).build(els, onFirstPage=foot, onLaterPages=foot)
    return b.getvalue()


BULK_SQL = ("INSERT INTO attendance(emp_id,day,status,hours,ot_hours,company_id,dept_id,sponsor_id) VALUES(?,?,?,?,?,?,?,?) "
            "ON CONFLICT(emp_id,day) DO UPDATE SET status=excluded.status,hours=excluded.hours,ot_hours=excluded.ot_hours")


def bulk_places():
    """{emp_id: [(day, from_c, from_d, from_s, to_c, to_d, to_s)]} - where each person worked on which date."""
    t = q("SELECT emp_id, day, from_company, from_dept, from_sponsor, to_company, to_dept, to_sponsor FROM transfers ORDER BY day, id")
    out = {}
    for x in t.itertuples(index=False):
        out.setdefault(int(x.emp_id), []).append((x.day, _id(x.from_company), _id(x.from_dept), _id(x.from_sponsor),
                                                  _id(x.to_company), _id(x.to_dept), _id(x.to_sponsor)))
    return out


def place_on(tr, eid, ds, cur):
    """(company, section, kofil) of this person on that date, from the transfer history."""
    t = tr.get(eid)
    if not t:
        return cur
    last = None
    for x in t:
        if x[0] <= ds:
            last = x
    return (last[4], last[5], last[6]) if last else (t[0][1], t[0][2], t[0][3])


def bulk_build(e, d1, d2, force=None):
    """Grid for the chosen staff and period: saved records are shown as they are; other working days start as P,
    Fridays / special holidays start as O and are saved too. Any date (past or future) can be saved."""
    days = [d1 + timedelta(k) for k in range((d2 - d1).days + 1)]
    att = q("SELECT emp_id, day, status FROM attendance WHERE day BETWEEN ? AND ?", (str(d1), str(d2)))
    ex = {(int(t.emp_id), t.day): CODE.get(t.status, "P") for t in att.itertuples(index=False)}
    hol, tr, we = q("SELECT * FROM holidays"), bulk_places(), int(S("weekend"))
    dn, do_ = float(S("def_normal")), float(S("def_ot"))
    labs = [f"{d:%d} {d:%a}" for d in days]
    rows = []
    for r in e.itertuples(index=False):
        cur = (_id(r.company_id), _id(r.dept_id), _id(r.sponsor_id))
        rec = {"id": int(r.id), "Code": r.code, "Name": r.name, "Iqama ID": r.id_no or "", "Pay Type": r.pay_type,
               "Company": r.company or "", "Section": r.section or "", "Sponsor": r.sponsor or "",
               "Normal Hrs/day": dn, "OT Hrs/day": do_}
        for d, lab in zip(days, labs):
            ds = d.isoformat()
            code = ex.get((int(r.id), ds))
            if code is None:
                off = d.weekday() == we or hol_rate(hol, ds, *place_on(tr, int(r.id), ds, cur)) is not None
                code = "O" if off else "P"
            if force:
                code = force
            rec[lab] = code
        rows.append(rec)
    return pd.DataFrame(rows), days, labs, set(ex), tr


def bulk_rows(orig, ed, days, labs, ex_keys, tr, e, rewrite_p=False):
    """Records to write: new cells, and changed saved cells (untouched saved cells keep their own hours)."""
    cur_by = {int(r.id): (_id(r.company_id), _id(r.dept_id), _id(r.sponsor_id)) for r in e.itertuples(index=False)}
    out = []
    for i in range(len(ed)):
        er, orow = ed.iloc[i], orig.iloc[i]
        eid = int(er["id"])
        for d, lab in zip(days, labs):
            new, old = er[lab], orow[lab]
            if new is None or pd.isna(new) or new == "":
                continue
            ds = d.isoformat()
            if (eid, ds) in ex_keys and new == old and not (rewrite_p and new == "P"):
                continue
            pr = new == "P"
            c_, s_, k_ = place_on(tr, eid, ds, cur_by[eid])
            out.append((eid, ds, REV[new], float(er["Normal Hrs/day"]) if pr else 0.0,
                        float(er["OT Hrs/day"]) if pr else 0.0, c_, s_, k_))
    return out


def _selcol():
    try:
        return st.column_config.SelectboxColumn(options=["", "P", "A", "L", "R", "O"], width="small")
    except TypeError:
        return st.column_config.SelectboxColumn(options=["", "P", "A", "L", "R", "O"])


SCHEMA_VERSION = "2026-11-30d"   # change this whenever tables/settings change
DEFAULTS = {"company": "My Company", "currency": "SAR", "timezone": "Asia/Riyadh",
                "std_hours": "8", "work_days": "26", "ot_mult": "1.5", "date_fmt": "%d-%m-%Y", "gosi_pct": "0", "gosi_nat": "Saudi", "vat_pct": "15", "weekend": "4", "def_normal": "10", "def_ot": "2", "inc_years": "2", "inc_amount": "100", "inc_repeat": "No", "bulk_on": "Yes", "marquee_on": "Yes", "marquee_text": "RAFIK IT SOLUTION", "logo_b64": "", "logo_t1": "LABOUR", "logo_t2": "MANPOWER SUPPLY", "logo_t3": "SKILLED WORKFORCE · RECRUITMENT", "logo_pos": "Left", "logo_h": "40", "prepared_by": "", "pdf_head_bg": "#e3efe7", "pdf_head_fg": "#14472f", "pdf_tot_bg": "#fff4cf", "pdf_tot_fg": "#7c2d12", "lock_date": "", "inc_from": "", "logo_s1": "", "logo_s2": "", "logo_s3": "", "logo_c1": "#E0147A", "logo_c1t": "#FFFFFF", "logo_c2": "#0E3B29", "logo_c3": "#4A6A5B", "tb_font": "Helvetica", "tb_size": "", "tb_color": "#000000", "tn_font": "Same as text", "th_font": "Same as text", "th_scale": "100", **{f"hd{n}_{k}": v for n in (1, 2, 3) for k, v in (("font", "Helvetica"), ("size", ""), ("color", "#000000"), ("bold", "Yes"))}}


def init():
    for s in [
        "CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT)",
        "CREATE TABLE IF NOT EXISTS departments(id INTEGER PRIMARY KEY, name TEXT UNIQUE)",
        "CREATE TABLE IF NOT EXISTS sponsors(id INTEGER PRIMARY KEY, name TEXT UNIQUE, phone TEXT)",
        """CREATE TABLE IF NOT EXISTS employees(id INTEGER PRIMARY KEY, code TEXT UNIQUE, name TEXT,
            dept_id INT, sponsor_id INT, labour_type TEXT, pay_type TEXT, rate REAL,
            nationality TEXT, id_no TEXT, phone TEXT, join_date TEXT, active INT DEFAULT 1)""",
        """CREATE TABLE IF NOT EXISTS attendance(id INTEGER PRIMARY KEY, emp_id INT, day TEXT,
            status TEXT, in_t TEXT, out_t TEXT, hours REAL, UNIQUE(emp_id, day))""",
        "CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, pw TEXT, role TEXT)",
        "CREATE TABLE IF NOT EXISTS adjustments(id INTEGER PRIMARY KEY, emp_id INT, day TEXT, kind TEXT, amount REAL, note TEXT)",
        """CREATE TABLE IF NOT EXISTS leaves(id INTEGER PRIMARY KEY, emp_id INT, ltype TEXT,
            start TEXT, \"end\" TEXT, days INT, status TEXT)""",
    ]:
        q(s, fetch=False)
    defaults = DEFAULTS
    for k, v in defaults.items():
        q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT DO NOTHING", (k, v), fetch=False)
    q("CREATE TABLE IF NOT EXISTS companies(id INTEGER PRIMARY KEY, name TEXT UNIQUE, vat TEXT)", fetch=False)
    q("CREATE TABLE IF NOT EXISTS costs(id INTEGER PRIMARY KEY, day TEXT, category TEXT, emp_id INT, company_id INT, amount REAL, note TEXT)", fetch=False)
    q("CREATE TABLE IF NOT EXISTS bank_pay(id INTEGER PRIMARY KEY, emp_id INT, period_from TEXT, amount REAL, UNIQUE(emp_id, period_from))", fetch=False)
    q("CREATE TABLE IF NOT EXISTS emp_rates(id INTEGER PRIMARY KEY, emp_id INT, company_id INT, basic REAL, food REAL, ot_rate REAL, special REAL, bonus TEXT, "
      "UNIQUE(emp_id, company_id))", fetch=False)
    q("CREATE TABLE IF NOT EXISTS payroll_final(ym TEXT PRIMARY KEY, data TEXT, by_user TEXT, at_time TEXT, n_rows INT)", fetch=False)
    q("CREATE TABLE IF NOT EXISTS payroll_final_hist(id INTEGER PRIMARY KEY, ym TEXT, code TEXT, data TEXT, by_user TEXT, at_time TEXT, replaced_by TEXT, replaced_at TEXT)", fetch=False)
    q("CREATE TABLE IF NOT EXISTS payroll_final2(ym TEXT, code TEXT, company TEXT, section TEXT, data TEXT, by_user TEXT, at_time TEXT, PRIMARY KEY(ym, code))", fetch=False)
    try:    # an earlier version froze the whole month in one piece: move it into the per-worker table
        for r_ in q("SELECT ym, data, by_user, at_time FROM payroll_final").itertuples(index=False):
            j_ = json.loads(r_.data)
            for v_ in j_["data"]:
                d_ = dict(zip(j_["columns"], v_))
                q("INSERT INTO payroll_final2(ym,code,company,section,data,by_user,at_time) VALUES(?,?,?,?,?,?,?) ON CONFLICT(ym, code) DO NOTHING",
                  (r_.ym, str(d_.get("Code")), str(d_.get("Company") or ""), str(d_.get("Section") or ""), json.dumps(d_, default=str), r_.by_user, r_.at_time), fetch=False)
            q("DELETE FROM payroll_final WHERE ym=?", (r_.ym,), fetch=False)
    except Exception:
        pass
    q("CREATE TABLE IF NOT EXISTS emp_rate_hist(id INTEGER PRIMARY KEY, emp_id INT, company_id INT, from_day TEXT, until_day TEXT, basic REAL, food REAL, ot_rate REAL, "
      "special REAL, bonus TEXT)", fetch=False)
    q("CREATE TABLE IF NOT EXISTS heavy_allow(id INTEGER PRIMARY KEY, company_id INT, dept_id INT, amount REAL DEFAULT 0, UNIQUE(company_id, dept_id))", fetch=False)
    q("CREATE TABLE IF NOT EXISTS exh_rules(id INTEGER PRIMARY KEY, company_id INT, dept_id INT, mode TEXT, hours REAL DEFAULT 10, UNIQUE(company_id, dept_id))", fetch=False)
    q("CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY, ts TEXT, usr TEXT, action TEXT, tbl TEXT, detail TEXT)", fetch=False)
    q("""CREATE TABLE IF NOT EXISTS holidays(id INTEGER PRIMARY KEY, from_day TEXT, to_day TEXT, company_id INT, dept_id INT,
        sponsor_id INT, rate REAL DEFAULT 0, note TEXT)""", fetch=False)
    q("""CREATE TABLE IF NOT EXISTS commissions(id INTEGER PRIMARY KEY, person TEXT, phone TEXT, company_id INT, dept_id INT,
        sponsor_id INT, rate REAL DEFAULT 0, note TEXT, active INT DEFAULT 1)""", fetch=False)
    q("""CREATE TABLE IF NOT EXISTS transfers(id INTEGER PRIMARY KEY, emp_id INT, day TEXT, from_company INT, from_dept INT,
        from_sponsor INT, to_company INT, to_dept INT, to_sponsor INT, note TEXT)""", fetch=False)
    for t_, c_ in [("employees", "id_expiry TEXT"), ("employees", "company_id INT"), ("employees", "food_allow REAL DEFAULT 0"),
                   ("employees", "ot_rate REAL DEFAULT 0"), ("emp_rates", "from_day TEXT"), ("employees", "bill_rate REAL DEFAULT 0"),
                   ("employees", "pay_mode TEXT DEFAULT 'Bank'"), ("attendance", "company_id INT"), ("attendance", "dept_id INT"), ("attendance", "ot_hours REAL"), ("employees", "passport_no TEXT"), ("attendance", "sponsor_id INT"), ("companies", "cycle_day INT DEFAULT 1"), ("employees", "special_allow REAL DEFAULT 0"), ("employees", "other_allow REAL DEFAULT 0"), ("companies", "exh_mode TEXT DEFAULT 'Off'"), ("companies", "exh_hours REAL DEFAULT 10"), ("sponsors", "approved_by TEXT"), ("users", "perms TEXT"), ("users", "lock_ok INT DEFAULT 0"), ("users", "fin_ok INT DEFAULT 0"), ("companies", "cycle_month TEXT DEFAULT 'Start'"), ("employees", "bank_amount REAL DEFAULT 0"), ("companies", "ot_paid TEXT DEFAULT 'Yes'"), ("companies", "food_paid TEXT DEFAULT 'Yes'"), ("companies", "bonus_paid TEXT DEFAULT 'Yes'"), ("companies", "need_card TEXT DEFAULT 'No'"), ("heavy_allow", "mode TEXT DEFAULT 'Amount'")]:
        try:
            q(f"ALTER TABLE {t_} ADD COLUMN {c_}", fetch=False)
        except Exception:
            pass
    if q("SELECT COUNT(*) AS n FROM users").n[0] == 0:
        q("INSERT INTO users(username,pw,role) VALUES(?,?,?)", ("admin", pw("admin123"), "Admin"), fetch=False)
    if not PG:
        q("PRAGMA journal_mode=WAL", fetch=False)   # several people can read while one saves
    for ix in ("attendance(day)", "attendance(company_id)", "adjustments(day)", "adjustments(emp_id)", "costs(day)",
               "leaves(emp_id)", "transfers(emp_id)", "emp_rates(emp_id)", "emp_rate_hist(emp_id)", "employees(company_id)", "audit_log(ts)", "audit_log(usr)"):
        q(f"CREATE INDEX IF NOT EXISTS ix_{ix.replace('(', '_').replace(')', '')} ON {ix}", fetch=False)
    for nm_, col_ in (("ux_emp_idno", "id_no"), ("ux_emp_passport", "passport_no")):   # one person = one Iqama / passport
        try:
            q(f"CREATE UNIQUE INDEX IF NOT EXISTS {nm_} ON employees({col_}) WHERE {col_} IS NOT NULL AND {col_} <> ''", fetch=False)
        except Exception:
            pass          # old duplicates still exist: the Employees / Payroll pages list them until they are fixed


@st.cache_resource(show_spinner=False)
def _init_once(url, ver):
    init()
    return True


def init_guard():
    """Create / upgrade the tables once per server start (not on every click)."""
    if st.session_state.get("_db_ready") != SCHEMA_VERSION:
        _init_once(DBURL or DB, SCHEMA_VERSION)
        st.session_state["_db_ready"] = SCHEMA_VERSION


def S(k):
    r = q("SELECT v FROM settings WHERE k=?", (k,))
    if len(r):
        return r.iloc[0, 0]
    d = DEFAULTS.get(k, "")
    if k in DEFAULTS:
        q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT DO NOTHING", (k, d), fetch=False)
    return d


def today():
    return datetime.now(ZoneInfo(S("timezone"))).date()


def hrs(i, o):
    try:
        a = datetime.strptime(i, "%H:%M")
        b = datetime.strptime(o, "%H:%M")
        d = (b - a).total_seconds() / 3600
        return round(d + 24 if d < 0 else d, 2)
    except Exception:
        return 0.0


def emp_df(active=True):
    return q("""SELECT e.id, e.code, e.name, c.name AS company, d.name AS section, s.name AS sponsor, e.labour_type,
        e.pay_type, e.pay_mode, e.bank_amount, e.rate, e.food_allow, e.special_allow, e.other_allow, e.ot_rate, e.bill_rate, e.nationality, e.id_no, e.passport_no, e.phone, e.join_date, e.id_expiry, e.company_id, e.dept_id, e.sponsor_id, e.active
        FROM employees e LEFT JOIN companies c ON c.id=e.company_id LEFT JOIN departments d ON d.id=e.dept_id
        LEFT JOIN sponsors s ON s.id=e.sponsor_id WHERE (? IS NULL OR e.active=?)""", (None if active is None else int(bool(active)),) * 2)


def save_emp(d):
    cols = list(d)
    q(f"INSERT INTO employees({','.join(cols)}) VALUES({','.join('?' * len(cols))}) ON CONFLICT(code) DO UPDATE SET "
      + ",".join(f"{k}=excluded.{k}" for k in cols if k != "code"), tuple(d.values()), fetch=False)


def _nk(v):
    """Compare key: no spaces, upper case (so 'ab 12' = 'AB12')."""
    return re.sub(r"\s+", "", str(v if v is not None and str(v) != "nan" else "")).upper()


def emp_conflicts(code, idn, pas, skip_id=None):
    """Messages for every employee that already uses this Code / Iqama ID / Passport no. (empty list = all free)."""
    df = q("SELECT id, code, name, id_no, passport_no FROM employees")
    out = []
    for fld, val, label in (("code", code, "Code"), ("id_no", idn, "ID / Iqama no."), ("passport_no", pas, "Passport no.")):
        k = _nk(val)
        if not k:
            continue
        for r in df.itertuples():
            if r.id != skip_id and _nk(getattr(r, fld)) == k:
                out.append(f"{label} '{str(val).strip()}' is already used by {r.name} (code {r.code})")
    return out


def dup_report():
    """Employees that share the same Iqama ID or Passport no. (data entered before the rule existed)."""
    df = q("SELECT code, name, id_no, passport_no, active FROM employees")
    rows = []
    for fld, label in (("id_no", "ID / Iqama no."), ("passport_no", "Passport no.")):
        d = df[df[fld].map(_nk) != ""].assign(_k=lambda x: x[fld].map(_nk))
        for k, g in d.groupby("_k"):
            if len(g) > 1:
                rows.append({"Field": label, "Value": g[fld].iloc[0], "Persons": len(g),
                             "Employees": " | ".join(f"{r.code} {r.name}" for r in g.itertuples())})
    return pd.DataFrame(rows)


def nocard_warn():
    """After calc_payroll: workers who worked at a 'needs rate card' company without a rate card (their own rates were used)."""
    if not _NOCARD:
        return
    u = list(dict.fromkeys(_NOCARD))
    st.warning(f"⚠ {len(u)} worker(s) worked at a company that needs a rate card but have none - their own usual rates were used (marked 'Rate?' in the Remarks column). "
               "Add the rate cards in Transfer → 💳 Rate cards, then open this sheet again.\n\n" +
               ", ".join(f"{c_} {n_} ({co_})" for c_, n_, co_ in u[:40]) + (f" … and {len(u) - 40} more" if len(u) > 40 else ""))


def show_dups():
    """Red warning on the pages that matter (Employees, Payroll, Dashboard) while duplicates exist."""
    d = dup_report()
    if d.empty:
        return
    st.error(f"⚠ DUPLICATE: {len(d)} Iqama / Passport number(s) are used by more than one person. "
             "Correct them in Employees > Edit (a number must belong to ONE person only).")
    tbl(d, False)


def _norm_cb(key):
    """'All' is an option inside the box: choosing it clears the rest; choosing a specific item removes 'All'."""
    new, prev = st.session_state.get(key, []), st.session_state.get(key + "_prev", [])
    if "All" in new and len(new) > 1:
        new = ["All"] if "All" not in prev else [x for x in new if x != "All"]
    st.session_state[key] = st.session_state[key + "_prev"] = new


def msel(label, options, key, default_all=False, ph="All"):
    """Multiselect that has an 'All' option inside the box. Returns the selected list."""
    options = list(options)
    if key not in st.session_state:
        st.session_state[key] = st.session_state[key + "_prev"] = ["All"] if default_all else []
    st.session_state[key] = [x for x in st.session_state[key] if x == "All" or x in options]
    kind = key.rsplit("_", 1)[-1]
    if kind in _COL:
        st.markdown(f'<span class="cb cb-{kind}"></span>', unsafe_allow_html=True)
    try:
        st.multiselect(label, ["All"] + options, key=key, on_change=_norm_cb, args=(key,), placeholder=ph)
    except TypeError:   # very old Streamlit without 'placeholder'
        st.multiselect(label, ["All"] + options, key=key, on_change=_norm_cb, args=(key,))
    return list(st.session_state[key])


def eff(sel, options=()):
    """'All' (or every item) selected = no filter, so rows with empty company/section/kofil are kept too."""
    return [] if "All" in sel or (options and set(options) <= set(sel)) else sel


def dbox(col, label, value, key):
    """Date input inside a coloured frame (same look as the select frames)."""
    with col:
        st.markdown('<span class="cb cb-dt"></span>', unsafe_allow_html=True)
        return st.date_input(label, value, key=key)


YEARS = list(range(1900, 2051))      # every Year box in the software: 1900 - 2050


def year_opts(key):
    """Year list 1900-2050 that STARTS at the year chosen now (the open list shows it first, earlier years come after 2050)."""
    y = st.session_state.get(key)
    if y not in YEARS:
        y = min(max(today().year, 1900), 2050)
    i = YEARS.index(y)
    return YEARS[i:] + YEARS[:i]

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def cycle_range(y, m, cday, mode="Start"):
    """Pay period of the month m. mode 'Start': the month is named by the START date (day 21 of November -> 20 December).
    mode 'Closing': the month is named by the CLOSING date (December -> 21 November to 20 December)."""
    if mode == "Closing" and int(cday or 1) > 1:
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    start = date(y, m, min(max(int(cday or 1), 1), 28))
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    return start, date(ny, nm, start.day) - timedelta(days=1)


def pay_groups(y, m, co):
    """[(start, end, [companies])] - companies with the same pay cycle share one period."""
    cm = q("SELECT name, COALESCE(cycle_day,1) AS cd, COALESCE(cycle_month,'Start') AS cmo FROM companies")
    cd, cmo = dict(zip(cm.name, cm.cd)), dict(zip(cm.name, cm.cmo))
    groups = {}
    for n in (co or cm.name.tolist()):
        groups.setdefault(cycle_range(y, m, cd.get(n, 1), cmo.get(n, "Start")), []).append(n)
    if not co:   # staff with no company assigned yet
        groups.setdefault(cycle_range(y, m, 1), []).append("-")
    return [(str(a), str(b), v) for (a, b), v in sorted(groups.items())]


def dsel(col, label, options, index, key):
    with col:
        st.markdown('<span class="cb cb-dt"></span>', unsafe_allow_html=True)
        return st.selectbox(label, options, index=index, key=key)


def pay_filters(key):
    """Company, Sponsor/Kofil, ... then 'For the month of' (or custom dates). The pay period of every selected
    company is filled in from its cycle start day; results are shown group by group."""
    cos, secs, spns = (q(f"SELECT name FROM {t}").name.tolist() for t in ("companies", "departments", "sponsors"))
    c = st.columns(6 if key in ("pay", "rep") else 5)
    if key in ("pay", "rep"):       # salary payment: show only the Bank salary lines, only the Cash salary lines, or all
        with c[5]:
            _ps = msel("Payment", ["Bank salary", "Cash salary"], key + "_pm")
        st.session_state["_pm_" + key] = _ps[0] if len(_ps) == 1 and _ps[0] != "All" else "All"
    with c[0]:
        co = eff(msel("Company", cos, key + "_co"), cos)
    with c[1]:
        spn = eff(msel("Sponsor / Kofil", spns, key + "_spn"), spns)
    with c[2]:
        sec = eff(msel("Section", secs, key + "_sec"), secs)
    with c[3]:
        lt = eff(msel("Labour", ["Company", "Outside"], key + "_lab"), ["Company", "Outside"])
    with c[4]:
        pt = eff(msel("Pay type", ["Monthly", "Hourly"], key + "_pay"), ["Monthly", "Hourly"])
    td = today()
    c = st.columns([1, 0.8, 1.1, 1, 1])
    mo = dsel(c[0], "For the month of", MONTHS, td.month - 1, key + "_mo")
    yr = dsel(c[1], "Year", year_opts(key + "_yr"), 0, key + "_yr")
    custom = c[2].checkbox("Use custom dates", key=key + "_cu")
    if custom:
        d1, d2 = dbox(c[3], "From", td.replace(day=1), key + "a"), dbox(c[4], "To", td, key + "b")
        groups = [(str(d1), str(d2), co)]
        multi = None
    else:
        groups = pay_groups(yr, MONTHS.index(mo) + 1, co)
        fm = lambda x: date.fromisoformat(x).strftime("%d %b %Y")
        multi = groups if (key in ("pay", "rep") and not co and len(groups) > 1) else None   # All companies: ONE sheet, every worker by his own company's period
        st.info(f"For the month of **{mo.upper()}-{yr}**   |   Period:  " +
                "   ||   ".join(f"**{', '.join(v)}**: {fm(a)} to {fm(b)}" for a, b, v in groups))
    qs = search_box("🔎 Search name / code / Iqama / passport", key + "h")
    if custom:
        multi = None
    elif multi:
        groups = [(min(g[0] for g in groups), max(g[1] for g in groups), [])]
    st.session_state["_multi_" + key] = multi
    st.session_state["_ym_" + key] = None if custom else f"{yr}-{MONTHS.index(mo) + 1:02d}"
    st.session_state["_win_" + key] = None if custom else pay_groups(yr, MONTHS.index(mo) + 1, [])   # the pay period of EVERY company (each day is paid by the company where it was worked)
    st.session_state["_grp_" + key], st.session_state["_cyc_" + key] = groups, not custom
    st.session_state["_monlab"] = "" if custom else f"For the month of {mo}-{yr}"
    return min(g[0] for g in groups), max(g[1] for g in groups), sec, lt, pt, spn, co, qs


def _pm_txt(key):
    m = st.session_state.get("_pm_" + key, "All")
    return "" if m == "All" else f"  |  {m}"


def snap_all(ym, sec=(), lt=(), pt=(), spn=(), co=(), qs=""):
    """The frozen (finalized) payroll rows of that month, filtered like the live calculation. None = nothing is frozen."""
    d = q("SELECT data FROM payroll_final2 WHERE ym=?", (ym,))
    if d.empty:
        return None
    df = pd.DataFrame([json.loads(x) for x in d["data"]])
    if "Return" not in df.columns:                       # months frozen before the Return column existed
        df.insert(list(df.columns).index("Leave") + 1 if "Leave" in df.columns else len(df.columns), "Return", 0)
    for col, v in (("Section", sec), ("Labour", lt), ("Pay", pt), ("Sponsor", spn), ("Company", co)):
        if v and col in df:
            df = df[df[col].isin(v)]
    if qs:
        m = pd.Series(False, index=df.index)
        for c in ("Code", "Name", "Iqama ID", "Passport No"):
            m |= df[c].astype(str).str.contains(qs, case=False, na=False, regex=False)
        df = df[m]
    return df.reset_index(drop=True)


def snap_units(ym):
    """Finalized groups of a month: Company, Section, workers, who, when."""
    return q("SELECT company AS Company, section AS Section, COUNT(*) AS Workers, MAX(by_user) AS \"Finalized by\", MAX(at_time) AS \"At\" "
             "FROM payroll_final2 WHERE ym=? GROUP BY company, section ORDER BY company, section", (ym,))


def calc_multi(key, d1, d2, sec=(), lt=(), pt=(), spn=(), co=(), qs="", cyc=False, live=False):
    """calc_payroll where every day is paid in the pay period of the company where it was worked, and the worker is
    shown under his CURRENT company. Workers already finalized (frozen) for that month come from the saved rows and never change."""
    ym = st.session_state.get("_ym_" + key)
    fz = None if (live or not (cyc and ym)) else snap_all(ym, sec, lt, pt, spn, co, qs)
    if fz is not None:
        codes = set(q("SELECT code FROM payroll_final2 WHERE ym=?", (ym,))["code"])
    win = st.session_state.get("_win_" + key)
    if cyc and win:
        cm = q("SELECT id, name FROM companies")
        nid = dict(zip(cm.name, cm.id))
        wmap = {}
        for x, y, c in win:
            for n in c:
                wmap[None if n == "-" else int(nid[n])] = (x, y)
        out = calc_payroll(min(w[0] for w in win), max(w[1] for w in win), sec, lt, pt, spn, co, qs, cyc, True, wmap)
    else:
        out = calc_payroll(d1, d2, sec, lt, pt, spn, co, qs, cyc)
    if fz is not None and len(fz):
        parts = [p for p in (out[~out.Code.isin(codes)], fz) if len(p)]
        out = pd.concat(parts, ignore_index=True).sort_values("Code", kind="stable").reset_index(drop=True)
    return out


def _bank_editor(p, a, gi, mg=None):
    """Workers paid by 'Both': enter how much goes to the Bank THIS month (the rest is Cash). Saved per pay period."""
    b = p[p["Mode"] == "Both"] if len(p) else p
    if b.empty:
        return
    with st.expander(f"🏦 Type the Bank amount of this month here - {len(b)} worker(s) paid Bank + Cash  (period starting {a})", expanded=True):
        st.caption("Type how much of each worker's Net goes to the Bank this month. The rest is paid in Cash. "
                   "Empty = the monthly default saved in the Employee record is used.")
        ids = q("SELECT id, code FROM employees")
        idm = dict(zip(ids.code, ids.id))
        ed = pd.DataFrame({"Code": b.Code.values, "Name": b.Name.values, "Net": b.Net.values, "Bank amount": b.Bank.values})
        out = st.data_editor(ed, hide_index=True, use_container_width=True, disabled=["Code", "Name", "Net"], key=f"bk_{gi}_{a}",
                             column_config={"Bank amount": st.column_config.NumberColumn(min_value=0.0, format="%.2f")})
        if st.button("💾 Save bank amounts", key=f"bks_{gi}_{a}"):
            ps_ = {n_: x_ for x_, y_, cs_ in (mg or []) for n_ in cs_}            # All-companies sheet: each worker's own company period
            cm_ = dict(zip(b.Code, b.Company))
            for c_, v_ in zip(out.Code, out["Bank amount"]):
                if c_ in idm and v_ == v_ and v_ is not None:
                    q("INSERT INTO bank_pay(emp_id, period_from, amount) VALUES(?,?,?) ON CONFLICT(emp_id, period_from) DO UPDATE SET amount=excluded.amount",
                      (int(idm[c_]), str(ps_.get(cm_.get(c_) or "-", a)), float(v_)), fetch=False)
            st.success("Saved")
            st.rerun()


def pm_filter(p, key):
    """Payroll lines of the chosen Payment type. Bank salary = Bank workers + the Bank part of 'Both' workers;
    Cash salary = Cash workers + the Cash part of 'Both' workers. A 'Both' worker keeps BOTH his Bank and his Cash amount visible."""
    m = st.session_state.get("_pm_" + key, "All")
    if m == "All" or p.empty or "Mode" not in p.columns:
        return p
    p = p.copy()
    both = p["Mode"] == "Both"
    if m == "Bank salary":
        keep = (p["Mode"] == "Bank") | (both & (p["Bank"] > 0))
        p = p[keep]
    else:
        keep = ~p["Mode"].isin(["Bank", "Both"]) | (both & (p["Cash"] > 0))
        p = p[keep]
    return p


def filters(key):
    """Every page, ONE row: From, To, Company, Section, Labour, Pay type, Sponsor/Kofil (+ search below)."""
    cos, secs, spns = (q(f"SELECT name FROM {t}").name.tolist() for t in ("companies", "departments", "sponsors"))
    c = st.columns([1, 1, 1.15, 1.15, 1, 1, 1.15])
    d1 = dbox(c[0], "From", today().replace(day=1), key + "a")
    d2 = dbox(c[1], "To", today(), key + "b")
    with c[2]:
        co = eff(msel("Company", cos, key + "_co"), cos)
    with c[3]:
        sec = eff(msel("Section", secs, key + "_sec"), secs)
    with c[4]:
        lt = eff(msel("Labour", ["Company", "Outside"], key + "_lab"), ["Company", "Outside"])
    with c[5]:
        pt = eff(msel("Pay type", ["Monthly", "Hourly"], key + "_pay"), ["Monthly", "Hourly"])
    with c[6]:
        spn = eff(msel("Sponsor / Kofil", spns, key + "_spn"), spns)
    qs = search_box("🔎 Search name / code / Iqama / passport", key + "h")
    st.session_state["_monlab"] = ""
    return str(d1), str(d2), sec, lt, pt, spn, co, qs


def apply_f(df, sec=(), lt=(), pt=(), spn=(), co=(), qs=""):
    for col, v in (("section", sec), ("labour_type", lt), ("pay_type", pt), ("sponsor", spn), ("company", co)):
        if v and col in df:
            df = df[df[col].isin(v)]
    cols = [c for c in ("code", "name", "employee", "id_no", "iqama_id", "passport_no", "phone", "Code", "Name", "Iqama ID", "Passport No") if c in df]
    if qs and cols:
        m = pd.Series(False, index=df.index)
        for c in cols:
            m |= df[c].astype(str).str.contains(qs, case=False, na=False, regex=False)
        df = df[m]
    return df


RATECOLS = {"rate", "Rate", "Monthly Basic Rate", "Monthly Basic", "Hr Rate", "OT Rate", "OT_Rate", "ot_rate", "bill_rate", "Rate/hr", "active",
            "id", "monthly_basic_rate", "current_basic", "hr_rate", "Years", "Monthly wage", "cycle_day"}


def add_total(df, total=True):
    """S/L serial numbers + a TOTAL row (sum of every numeric column except rates)."""
    if df.empty:
        return df
    d = fmt_dates(df).copy()
    fc = d.columns[1] if d.columns[0] == "S/L" and len(d.columns) > 1 else d.columns[0]
    if d[fc].astype(str).str.upper().str.startswith("TOTAL").any():
        return d
    if "S/L" not in d.columns:
        d.insert(0, "S/L", [str(k) for k in range(1, len(d) + 1)])
    else:
        d["S/L"] = d["S/L"].astype(str)
    isn = lambda c: pd.api.types.is_numeric_dtype(d[c]) and not pd.api.types.is_bool_dtype(d[c])
    num = [c for c in d.columns if isn(c) and c not in RATECOLS and "rate" not in str(c).lower()]
    keep = [c for c in d.columns if c in ("Monthly Basic Rate", "Monthly Basic") and c not in num]   # payroll: total of the monthly basic rates too
    if not total or not (num or keep):
        return d
    t = {c: (float("nan") if isn(c) else "") for c in d.columns}
    t.update({c: round(float(d[c].sum()), 2) for c in num})
    t.update({c: round(float(pd.to_numeric(d[c], errors="coerce").sum()), 2) for c in keep})
    t[next(c for c in d.columns if c != "S/L" and not isn(c))] = f"TOTAL ({len(d)})"
    ints = [c for c in d.columns if pd.api.types.is_integer_dtype(d[c])]
    out = pd.concat([d, pd.DataFrame([t])], ignore_index=True)
    for c in ints:   # counts (days, persons) stay whole numbers
        out[c] = out[c].astype("Int64")
    return out


def _pay_html(d):
    """Payroll sheet on screen - same layout as the printed sheet: Employee / Attendance / Salary / Remarks bands,
    boxed groups, S/L spanning both heading rows, TOTAL (n) centred over the label columns, coloured TOTAL row."""
    cols = list(d.columns)
    n = len(cols)
    hb, hf, tb, tf = S("pdf_head_bg"), S("pdf_head_fg"), S("pdf_tot_bg"), S("pdf_tot_fg")
    sl = cols[0] == "S/L"
    th = f"background:{hb};color:{hf};border:1px solid {hf};padding:3px 6px;text-align:center;font-weight:800;position:sticky;"
    top1, edge = "", {0: 1} if sl else {}
    j = 1 if sl else 0
    if sl:
        top1 += f'<th rowspan="2" style="{th}top:0;border:1px solid {hf}">S/L</th>'
    while j < n:
        g = _PGROUP.get(cols[j])
        k = j
        while k + 1 < n and _PGROUP.get(cols[k + 1]) == g:
            k += 1
        top1 += f'<th colspan="{k - j + 1}" style="{th}top:0;border:1px solid {hf};font-size:15px">{html.escape(g or "")}</th>'
        edge[j], edge[k] = 1, 1
        j = k + 1
    top2 = "".join(f'<th style="{th}top:25px;white-space:nowrap;border-top:1px solid {hf};border-bottom:1px solid {hf}">{html.escape(str(c))}</th>' for c in cols[1 if sl else 0:])

    def side(i):
        g_ = lambda x: None if x < 0 or x >= n else (cols[x] == "S/L", _PGROUP.get(cols[x]))
        return (f"border-left:1px solid {hf};" if i == 0 or g_(i) != g_(i - 1) else "") + \
               (f"border-right:1px solid {hf};" if i == n - 1 or g_(i) != g_(i + 1) else "")

    red = set(_red_rows(d))                    # more than 1 absent day: Net amount in red
    red_i = {cols.index(c_) for c_ in _RED_COLS if c_ in cols}

    def cell(v, i, rd=False):
        sd = side(i) + ("color:#d00000;font-weight:800;" if rd and i in red_i else "")
        if isinstance(v, float):
            c = f'<td class="r" style="{sd}">' + (f"{v:,.2f}" if v == v else "") + "</td>"
        elif isinstance(v, (int,)) and not isinstance(v, bool) or hasattr(v, "item") and not isinstance(v, str):
            vv = v.item() if hasattr(v, "item") else v
            c = f'<td class="r" style="{sd}">' + (f"{vv:,.2f}" if isinstance(vv, float) and vv == vv else "" if isinstance(vv, float) else str(vv)) + "</td>"
        elif cols[i] == "Sponsor" and _AR_RE.search(str(v)):        # English on top, Arabic below (the width follows the longer line)
            en_, ar_ = _sp_split(v)
            c = (f'<td style="{sd}line-height:1.25">{html.escape(en_)}<br>'
                 f'<span dir="rtl" style="display:block;text-align:left;font-size:13px">{html.escape(ar_)}</span></td>')
        else:
            c = f'<td style="{sd}">{html.escape(str(v))}</td>'
        return c

    rows = []
    for ri_, r in enumerate(d.itertuples(index=False)):
        vals = list(r)
        tot = any(str(v).startswith("TOTAL") for v in vals)
        if tot:
            lab = next(str(v) for v in vals if str(v).startswith("TOTAL"))
            kk = next((i for i, v in enumerate(vals) if i > 0 and str(v) not in ("", "nan", "None") and not str(v).startswith("TOTAL")), 0)
            if kk > 1:
                tds = f'<td colspan="{kk}" style="text-align:center;border-left:1px solid {hf};border-right:1px solid {hf}">{html.escape(lab)}</td>'
                tds += "".join(cell(v, i) for i, v in enumerate(vals) if i >= kk)
                rows.append(f'<tr class="t">{tds}</tr>')
                continue
        tds = "".join(cell(v, i, ri_ in red) for i, v in enumerate(vals))
        rows.append(f'<tr class="t">{tds}</tr>' if tot else f"<tr>{tds}</tr>")
    css = (f'<style>.pt td{{border:1px solid #d0d7d3;padding:2px 6px;white-space:nowrap}}.pt td.r{{text-align:right}}.pt th{{font-weight:800!important}}'
           f'.pt td{{font-size:12.5px}}'
           f'.pt tr.t td{{background:{tb};color:{tf};font-weight:800;border-top:1px solid {hf};border-bottom:1px solid {hf}}}</style>')
    page = (css + f'<div style="overflow:auto;max-height:620px;background:#fff;border-radius:8px"><table class="pt" style="border-collapse:collapse;'
            f'font-size:12px;width:100%"><thead><tr>{top1}</tr><tr>{top2}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    if hasattr(st, "html"):
        st.html(page)
    else:
        st.markdown(page, unsafe_allow_html=True)


def _plain_html(d):
    """Any other table as the same kind of HTML table as the salary sheet: header colours, TOTAL row, pink row highlight under the mouse."""
    hb, hf, tb, tf = S("pdf_head_bg"), S("pdf_head_fg"), S("pdf_tot_bg"), S("pdf_tot_fg")
    th = f"background:{hb};color:{hf};border:1px solid {hf};padding:3px 6px;text-align:center;font-weight:800;position:sticky;top:0;white-space:nowrap"
    def _h(c):
        c = str(c)
        if "\n" in c:        # day column: date on the first line, small weekday below
            a_, b_ = c.split("\n", 1)
            return f'<th style="{th};padding:2px 3px;line-height:1.05">{html.escape(a_)}<br><span style="font-size:9px;font-weight:600">{html.escape(b_)}</span></th>'
        return f'<th style="{th}">{html.escape(c)}</th>'
    head = "".join(_h(c) for c in d.columns)
    rows = []
    for r in d.itertuples(index=False):
        vals = list(r)
        tot = any(str(v).startswith("TOTAL") for v in vals)
        tds = []
        for v in vals:
            vv = v.item() if hasattr(v, "item") and not isinstance(v, str) else v
            if vv is None or (isinstance(vv, float) and vv != vv):
                tds.append("<td></td>")
            elif isinstance(vv, float):
                tds.append(f'<td class="r">{vv:,.2f}</td>')
            elif isinstance(vv, int) and not isinstance(vv, bool):
                tds.append(f'<td class="r">{vv}</td>')
            else:
                tds.append(f"<td>{html.escape(str(vv))}</td>")
        rows.append(f'<tr class="t">{"".join(tds)}</tr>' if tot else f'<tr>{"".join(tds)}</tr>')
    css = (f'<style>.pt td{{border:1px solid #d0d7d3;padding:2px 6px;white-space:nowrap}}.pt td.r{{text-align:right}}'
           f'.pt tr.t td{{background:{tb};color:{tf};font-weight:800;border-top:1px solid {hf};border-bottom:1px solid {hf}}}</style>')
    page = (css + f'<div style="overflow:auto;max-height:560px;background:#fff;border-radius:8px"><table class="pt" style="border-collapse:collapse;font-size:13px;width:100%">'
            f'<thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    if hasattr(st, "html"):
        st.html(page)
    else:
        st.markdown(page, unsafe_allow_html=True)


def tbl(df, total=True):
    """Show a table with S/L and a coloured, bold TOTAL row."""
    d = add_total(df, total)
    if _is_pay(d.columns) and len(d) <= 1500:
        _pay_html(d)
        return
    if len(d) <= 800 and (len(d.columns) <= 40 or any("\n" in str(c) for c in d.columns) and len(d.columns) <= 90):
        try:
            _plain_html(d)
            return
        except Exception:
            pass
    try:
        isT = d.astype(str).apply(lambda r: r.str.startswith("TOTAL").any(), axis=1)
        sty = d.style.format(precision=2, na_rep="").apply(
            lambda r: ["background-color:#fde68a;color:#7c2d12;font-weight:800" if isT[r.name] else "" for _ in r], axis=1)
        st.dataframe(sty, use_container_width=True, hide_index=True)
    except Exception:
        st.dataframe(d, use_container_width=True, hide_index=True)


def search_box(label, key):
    """Search that filters while you type (needs the 'streamlit-keyup' package; falls back to Enter-to-search)."""
    try:
        from st_keyup import st_keyup
        return st_keyup(label, key=key, debounce=250) or ""
    except Exception:
        return st.text_input(label, key=key)


def sign(df):
    df = df.copy()
    df["Signature"], df["Finger"] = "", ""
    return df


def dmy(x):
    try:
        return date.fromisoformat(str(x)[:10]).strftime("%d/%m/%Y")
    except Exception:
        return str(x)


ISO_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
EMPTY = ("", "None", "nan", "NaT")


def date_cols(df):
    """Text columns whose filled cells are all ISO dates (2026-11-20)."""
    out = []
    for c in df.columns:
        if not pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):   # object or string dtype
            v = df[c].dropna().astype(str)
            v = v[~v.isin(EMPTY)]
            if len(v) and v.map(lambda x: bool(ISO_RE.fullmatch(x))).all():
                out.append(c)
    return out


def fmt_dates(df):
    """Show every date column as DD/MM/YYYY."""
    cols = date_cols(df)
    if not cols:
        return df
    df = df.copy()
    for c in cols:
        df[c] = df[c].map(lambda v: dmy(v) if str(v) not in EMPTY else v)
    return df


def to_iso(v):
    """DD/MM/YYYY (or YYYY-MM-DD) -> YYYY-MM-DD, None when it is not a real date."""
    v = str(v).strip()
    if ISO_RE.fullmatch(v):
        return v
    m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", v)
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat() if m else None
    except ValueError:
        return None


def maybe_dmy(v):
    return dmy(v) if isinstance(v, str) and ISO_RE.fullmatch(v) else v


class Hdr(str):
    """Header text that also carries its parts (company, kofil, month) for the custom print."""


def hdr_of(d1, d2, sec=(), lt=(), pt=(), spn=(), co=(), qs=""):
    j = lambda x: ", ".join(x) if x else "All"
    h = Hdr(f"Period: {dmy(d1)} to {dmy(d2)}   |   Company: {j(co)}   |   Sponsor: {j(spn)}   |   Section: {j(sec)}   |   "
            f"Labour: {j(lt)}   |   Pay type: {j(pt)}")
    h.co, h.kofil = j(co), j(spn)
    h.left = [f"Period from: {dmy(d1)}  to  {dmy(d2)}", f"Section: {j(sec)}, Labour: {j(lt)}, Pay type: {j(pt)}"]
    h.month = st.session_state.get("_monlab", "") or f"{dmy(d1)} to {dmy(d2)}"
    h.sponsors = list(spn)
    return h


FONTS = {"Helvetica": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique"),
         "Times": ("Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic"),
         "Courier": ("Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique")}
STYLES = ["Regular", "Bold", "Italic", "Bold Italic"]


@st.cache_resource(show_spinner=False)
def _font_index():
    """{family: {style: .ttf path}} found in the 'fonts' folder next to this file and in the system font folders."""
    import os
    import re
    idx = {}
    try:
        here = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        here = os.getcwd()
    for d in (os.path.join(here, "fonts"), here, "/usr/share/fonts", os.path.expanduser("~/.fonts")):
        for root, _, fs in os.walk(d):
            for f in fs:
                m = re.match(r"^([A-Za-z0-9]+)(?:-(Regular|Bold|Italic|BoldItalic|Oblique|BoldOblique))?\.ttf$", f)
                if not m:
                    continue
                stl = {"Oblique": "Italic", "BoldOblique": "BoldItalic"}.get(m.group(2), m.group(2)) or "Regular"
                if re.search(r"(Bold|Italic|Oblique|Emoji|Math)", m.group(1)) and not m.group(2):
                    continue                       # separate weight files / symbol fonts are not families
                fam = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", m.group(1))
                for a_, b_ in (("Deja Vu", "DejaVu"), ("Sans3", "Sans 3"), ("DMSans", "DM Sans")):
                    fam = fam.replace(a_, b_)
                idx.setdefault(fam, {}).setdefault(stl, os.path.join(root, f))
    if "Carlito" in idx and "Calibri" not in idx:            # Calibri itself is not free; Carlito is its look-alike with the same letter widths
        idx["Calibri"] = idx["Carlito"]
    return {k: v for k, v in idx.items() if "Regular" in v}


def font_families():
    return list(FONTS) + [f for f in sorted(_font_index()) if f not in FONTS]


def _fonts(family="Helvetica", style="Regular"):
    if family in FONTS:
        f = FONTS[family]
        return f[STYLES.index(style) if style in STYLES else 0], f[1]   # body font, bold font (header / TOTAL row)
    idx = _font_index().get(family)
    if not idx:
        return _fonts("Helvetica", style)
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    def reg(k):
        path = idx.get(k) or idx["Regular"]
        nm = f"{family}-{k if k in idx else 'Regular'}"
        if nm not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(nm, path))
        return nm
    want = {"Regular": "Regular", "Bold": "Bold", "Italic": "Italic", "Bold Italic": "BoldItalic"}.get(style, "Regular")
    return reg(want), reg("Bold")


# ---------------- Arabic / Urdu text in the PDFs: letters are joined (initial / medial / final forms), the line is put in
# visual order and a font that has Arabic glyphs (DejaVu Sans - installed through packages.txt) is used for those cells only.
_AR_RE = re.compile("[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_AR_FORMS = {}
_AR_LIG = {}


def _ar_init():
    if _AR_FORMS:
        return
    import unicodedata
    kinds = {"<isolated>": "iso", "<initial>": "ini", "<medial>": "med", "<final>": "fin"}
    for cp in list(range(0xFB50, 0xFDFF)) + list(range(0xFE70, 0xFEFF)):
        ch = chr(cp)
        dec = unicodedata.decomposition(ch)
        if not dec.startswith("<"):
            continue
        tag, _, rest = dec.partition(" ")
        k = kinds.get(tag)
        if not k:
            continue
        parts = [chr(int(x, 16)) for x in rest.split()]
        if len(parts) == 1:
            _AR_FORMS.setdefault(parts[0], {}).setdefault(k, ch)
        elif len(parts) == 2 and parts[0] == "\u0644" and parts[1] in "\u0622\u0623\u0625\u0627":                 # lam + alef ligatures
            _AR_LIG.setdefault(parts[1], {}).setdefault(k, ch)
    _AR_FORMS.setdefault("\u0640", {}).update({"iso": "\u0640", "ini": "\u0640", "med": "\u0640", "fin": "\u0640"})   # tatweel joins both sides


def _ar_shape(s):
    _ar_init()
    ch = [c for c in s if not (0x064B <= ord(c) <= 0x065F or ord(c) == 0x0670)]      # drop the small vowel marks
    out, i, n = [], 0, len(ch)
    can_next = lambda c: "ini" in _AR_FORMS.get(c, {})          # this letter can join the letter AFTER it
    can_prev = lambda c: "fin" in _AR_FORMS.get(c, {})          # this letter can join the letter BEFORE it
    while i < n:
        c = ch[i]
        joined_prev = i > 0 and can_next(ch[i - 1]) and (can_prev(c) or (c == "\u0644" and i + 1 < n and ch[i + 1] in _AR_LIG))
        if c == "\u0644" and i + 1 < n and ch[i + 1] in _AR_LIG:
            f = _AR_LIG[ch[i + 1]]
            out.append(f.get("fin" if joined_prev else "iso") or f.get("iso") or c)
            i += 2
            continue
        f = _AR_FORMS.get(c)
        if not f:
            out.append(c)
            i += 1
            continue
        joined_next = i + 1 < n and can_next(c) and (can_prev(ch[i + 1]) or (ch[i + 1] == "\u0644"))
        k = "med" if joined_prev and joined_next else "fin" if joined_prev else "ini" if joined_next else "iso"
        out.append(f.get(k) or f.get("iso") or c)
        i += 1
    return "".join(out)


def _ar(s):
    """Text with Arabic letters -> the string to DRAW left to right (shaped + visual order). Other text is returned unchanged."""
    s = "" if s is None else str(s)
    if not _AR_RE.search(s):
        return s
    sh = _ar_shape(s)
    typ = []
    for c in sh:
        if _AR_RE.search(c):
            typ.append("R")
        elif c.isalnum():
            typ.append("L")
        else:
            typ.append("N")
    base = next((t for t in typ if t != "N"), "L")
    for i, t in enumerate(typ):                                  # neutrals take the direction around them, else the base one
        if t == "N":
            a = next((typ[j] for j in range(i - 1, -1, -1) if typ[j] != "N"), None)
            b = next((typ[j] for j in range(i + 1, len(typ)) if typ[j] != "N"), None)
            typ[i] = a if a == b and a else base
    runs, cur = [], None
    for c, t in zip(sh, typ):
        if cur and cur[0] == t:
            cur[1].append(c)
        else:
            cur = [t, [c]]
            runs.append(cur)
    out = [("".join(reversed(r)) if t == "R" else "".join(r)) for t, r in runs]
    return "".join(reversed(out) if base == "R" else out)


@st.cache_resource(show_spinner=False)
def _ttf_files():
    """{lower-case file name: path} of every .ttf in the 'fonts' folder next to this file, the system font folders and matplotlib."""
    out = {}
    try:
        here = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        here = os.getcwd()
    dirs = [os.path.join(here, "fonts"), here, "/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts")]
    try:
        import matplotlib
        dirs.append(os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf"))
    except Exception:
        pass
    for d in dirs:
        for root, _, fs in os.walk(d):
            for f in fs:
                if f.lower().endswith(".ttf"):
                    out.setdefault(f.lower(), os.path.join(root, f))
    return out


_AR_ERR = []


def _arfonts():
    """(regular, bold) font names that have Arabic letters, or None when no such font file can be loaded."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    reg_names = pdfmetrics.getRegisteredFontNames()
    if "HRM-AR" in reg_names and "HRM-AR-Bold" in reg_names:
        return "HRM-AR", "HRM-AR-Bold"
    files = _ttf_files()
    for reg, bold in (("dejavusans.ttf", "dejavusans-bold.ttf"), ("dejavusans-regular.ttf", "dejavusans-bold.ttf"),
                      ("freesans.ttf", "freesansbold.ttf"), ("freeserif.ttf", "freeserifbold.ttf"),
                      ("notosansarabic-regular.ttf", "notosansarabic-bold.ttf"), ("notonaskharabic-regular.ttf", "notonaskharabic-bold.ttf"),
                      ("arial.ttf", "arialbd.ttf"), ("tahoma.ttf", "tahomabd.ttf")):
        if reg not in files:
            continue
        try:
            f_reg = TTFont("HRM-AR", files[reg])
            if 0xFEE3 not in f_reg.face.charToGlyph:                       # no Arabic letters in this font
                continue
            f_b = TTFont("HRM-AR-Bold", files.get(bold, files[reg]))
            pdfmetrics.registerFont(f_reg)
            pdfmetrics.registerFont(f_b)
            try:
                pdfmetrics.registerFontFamily("HRM-AR", normal="HRM-AR", bold="HRM-AR-Bold", italic="HRM-AR", boldItalic="HRM-AR-Bold")
            except Exception:
                pass
            return "HRM-AR", "HRM-AR-Bold"
        except Exception as e:
            _AR_ERR.append(f"{reg}: {e}")
    if not st.session_state.get("_ar_warned"):
        st.session_state["_ar_warned"] = True
        st.warning("No font with Arabic letters could be loaded on the server, so Arabic names print as plain text in the PDF. "
                   "Put DejaVuSans.ttf and DejaVuSans-Bold.ttf into the 'fonts' folder next to hrm_app.py. " + " ".join(_AR_ERR[-2:]))
    return None


def _afont(txt, fn):
    """The font to draw txt (already shaped) with: Arabic text gets the Arabic font (bold when fn is bold); never an unknown name."""
    if txt and _AR_RE.search(txt):
        a = _arfonts()
        if a:
            return a[1] if "Bold" in fn else a[0]
        return "Helvetica-Bold" if "Bold" in fn else "Helvetica"
    return fn


def _arp(s):
    """Paragraph-safe markup for text that may contain Arabic."""
    t = _ar(s)
    e = html.escape(t)
    a = _arfonts()
    return f'<font name="{a[0]}">{e}</font>' if (a and _AR_RE.search(t)) else e


def _astyle(cl, rep_, istot):
    """FONTNAME commands for the table cells that hold Arabic text."""
    cmds = []
    for r, row in enumerate(cl):
        for c_, v in enumerate(row):
            if isinstance(v, str) and _AR_RE.search(v):
                cmds.append(("FONTNAME", (c_, r), (c_, r), _afont(v, "Bold" if (r < rep_ or (istot and r == len(cl) - 1)) else "Regular")))
    return cmds


def _cstr(c, x, y, txt, fn, sz, how="l"):
    """drawString / drawCentredString / drawRightString that understands Arabic."""
    t = _ar(txt)
    c.setFont(_afont(t, fn), sz)
    {"l": c.drawString, "c": c.drawCentredString, "r": c.drawRightString}[how](x, y, t)


def _sw(txt, fn, sz):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    return stringWidth(txt, _afont(txt, fn), sz)


def approvers(hdr, df):
    """[(kofil, approved-by name)] for the kofil(s) of this document."""
    names = list(getattr(hdr, "sponsors", []) or [])
    if not names:
        for c in ("Sponsor", "sponsor", "Kofil", "kofil", "to_kofil"):
            if c in df.columns:
                names = [v for v in df[c].dropna().astype(str).unique() if v and v != "-" and not v.startswith("TOTAL")]
                break
    m = {n: a for n, a in q("SELECT name, approved_by FROM sponsors").values.tolist()}
    return [(n, m[n]) for n in names if isinstance(m.get(n), str) and m[n].strip()]


def _draw_approved(c, W, appr, m):
    """(old bottom-right stamp - not used any more; the signature block now sits right under the TOTAL row)"""
    return


def _sign_block(width, appr):
    """'Prepared by' (left) and 'Approved by' + kofil approver name (right), right under the last row of the table."""
    from reportlab.platypus import Flowable
    prep = str(S("prepared_by") or "")

    class _Sign(Flowable):
        def __init__(self):
            super().__init__()
            self.width, self.height = width, 34

        def wrap(self, aw, ah):
            return self.width, self.height

        def draw(self):
            from reportlab.pdfbase.pdfmetrics import stringWidth
            c, h = self.canv, self.height
            ins = 45                                   # both blocks sit a little in from the page edges

            def block(cx, label, name):                # the label is centred over the name, whatever its length
                _cstr(c, cx, h - 9, label, "Helvetica", 8, "c")
                _cstr(c, cx, h - 24, name, "Helvetica-Bold", 11, "c")
            lab = "Prepared by"
            w1 = max(_sw(lab, "Helvetica", 8), _sw(_ar(prep), "Helvetica-Bold", 11))
            block(ins + w1 / 2, lab, prep)
            x = self.width - ins                       # right edge of the first 'Approved by' block
            for spn_, name in appr:
                lab = "Approved by" + (f"  ({spn_})" if len(appr) > 1 else "")
                w2 = max(_sw(lab, "Helvetica", 8), _sw(_ar(name), "Helvetica-Bold", 11))
                block(x - w2 / 2, lab, name)
                x -= max(w2, 120) + 70
    return _Sign()


def _logo():
    """(image, icon width, height, position, info) - logo picture + the three text lines from Settings, or None."""
    t = [str(S(k) or "").strip() for k in ("logo_t1", "logo_t2", "logo_t3")]
    ir, iw_ = None, 0.0
    lh = float(S("logo_h") or 40)
    if S("logo_b64"):
        try:
            import base64
            from reportlab.lib.utils import ImageReader
            ir = ImageReader(io.BytesIO(base64.b64decode(S("logo_b64"))))
            w0, h0 = ir.getSize()
            iw_ = lh * w0 / h0
        except Exception:
            ir = None
    if ir is None and not any(t):
        return None
    from reportlab.pdfbase.pdfmetrics import stringWidth
    def _sz(k, auto):                              # Settings: size in pt, empty / 0 = automatic (follows the logo height)
        try:
            v = float(S(k))
            return v if v > 0 else auto
        except (TypeError, ValueError):
            return auto
    s1, s2, s3 = _sz("logo_s1", lh * 0.12), _sz("logo_s2", lh * 0.175), _sz("logo_s3", lh * 0.105)
    pad = lh * 0.12
    wd = [stringWidth(t[0], "Helvetica-Bold", s1) + 2 * pad if t[0] else 0,
          stringWidth(t[1], "Helvetica-Bold", s2) if t[1] else 0, stringWidth(t[2], "Helvetica", s3) if t[2] else 0]
    tw = max(wd)
    gap = lh * 0.04 if (ir is not None and tw) else 0
    return ir, iw_, lh, S("logo_pos"), dict(t=t, sz=(s1, s2, s3), pad=pad, tw=tw, gap=gap, total=iw_ + gap + tw)


def _hl(n, dsize):
    """(font name, size, colour) of header line n (1 company, 2 Sponsor, 3 month) - chosen in Settings."""
    reg, bold = _fonts(S(f"hd{n}_font") or "Helvetica", "Regular")
    try:
        sz = float(S(f"hd{n}_size"))
        sz = sz if sz > 0 else dsize
    except (TypeError, ValueError):
        sz = dsize
    return (bold if (S(f"hd{n}_bold") or "Yes") == "Yes" else reg), sz, _hexc(f"hd{n}_color", "#000000")


def _hexc(k, default):
    from reportlab.lib import colors
    try:
        return colors.HexColor(str(S(k) or default))
    except Exception:
        return colors.HexColor(default)


def _draw_logo(c, W, H, m, lg):
    """Logo (picture + your text lines) on the top row of every page: left / centre / right as chosen in Settings."""
    if not lg:
        return
    ir, iw_, h, pos, f = lg
    x0 = m if pos == "Left" else (W - m - f["total"] if pos == "Right" else (W - f["total"]) / 2)
    top = H - m
    c.saveState()
    if ir is not None:
        c.drawImage(ir, x0, top - h, iw_, h, mask="auto")
    t, (s1, s2, s3), tw = f["t"], f["sz"], f["tw"]
    if any(t):
        x = x0 + iw_ + f["gap"]
        hb, hm, ht = s1 * 1.75, s2 * 1.2, s3 * 1.3
        th = (hb + 2 if t[0] else 0) + (hm + 2 if t[1] else 0) + (3 if t[1] and t[2] else 0) + (ht if t[2] else 0)
        y = top - max((h - th) / 2, 0)
        if t[0]:
            bw = f["tw"] if False else c.stringWidth(t[0], "Helvetica-Bold", s1) + 2 * f["pad"]
            c.setFillColor(_hexc("logo_c1", "#E0147A"))
            c.roundRect(x, y - hb, bw, hb, hb / 2, stroke=0, fill=1)
            c.setFillColor(_hexc("logo_c1t", "#FFFFFF"))
            c.setFont("Helvetica-Bold", s1)
            c.drawString(x + f["pad"], y - hb + (hb - s1) / 2 + s1 * 0.12, t[0])
            y -= hb + 2
        if t[1]:
            c.setFillColor(_hexc("logo_c2", "#0E3B29"))
            c.setFont("Helvetica-Bold", s2)
            c.drawString(x, y - s2 * 0.95, t[1])
            y -= hm + 2
        if t[1] and t[2]:
            c.setStrokeColorRGB(0.96, 0.64, 0)
            c.setLineWidth(1)
            c.line(x, y + 1, x + tw, y + 1)
            y -= 3
        if t[2]:
            c.setFillColor(_hexc("logo_c3", "#4A6A5B"))
            c.setFont("Helvetica", s3)
            c.drawString(x, y - s3 * 0.95, t[2])
    c.restoreState()


_NUMRE = re.compile(r"^-?[\d,]+(\.\d+)?$")


def _fx(fonts, i, default=None):
    return fonts[i] if len(fonts) > i and fonts[i] else default


def _cw(txt, j, nrows, fonts, bold_last, sz):
    """Width of one table cell: heading row (own font, size x header scale), TOTAL row (bold), figures (number font) or plain text."""
    if j == 0:
        return _sw(txt, fonts[1], sz * _fx(fonts, 3, 1.0))
    last = bold_last and j == nrows - 1
    nf = _fx(fonts, 2)
    if nf and _NUMRE.match(txt):
        return _sw(txt, _fx(fonts, 4, nf) if last else nf, sz)
    return _sw(txt, _fx(fonts, 5, fonts[1]) if last else fonts[0], sz)


def _pdf_fit(data, W, H, m, top, fs_max=8.0, check_h=True, bottom=None, fonts=("Helvetica", "Helvetica-Bold"), fixed=False,
             bold_last=False):
    """Largest font (>= 4pt) where every column is as wide as its widest text; returns font size and column widths."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    n, availw = len(data[0]), W - 2 * m - 2
    availh = H - (m if bottom is None else bottom) - top
    base = [max(_cw(r_[i], j, len(data), fonts, bold_last, 1) for j, r_ in enumerate(data)) for i in range(n)]
    fs = fs_max
    while not fixed and fs > 4:
        if sum(b * fs + 5 for b in base) <= availw and (not check_h or (fs * 1.15 + 3) * len(data) <= availh):
            break
        fs -= 0.25
    wid = [b * fs + 5 for b in base]
    k = availw / sum(wid) if sum(wid) > availw else min(availw / sum(wid), 1.5)
    return fs, [w * k for w in wid]


def _pdf_clip(data, wid, fs, fonts=("Helvetica", "Helvetica-Bold"), bold_last=False):
    """Cut text that is wider than its column (with '..'), so columns never overlap."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    out = []
    for j, row in enumerate(data):
        new = []
        for t_, w in zip(row, wid):
            while len(t_) > 1 and _cw(t_, j, len(data), fonts, bold_last, fs) > w - 3:
                t_ = t_[:-3] + ".." if len(t_) > 3 else t_[:-1]
            new.append(t_)
        out.append(new)
    return out


def _pdf_style(fs, istot, rowpad=1.5, fonts=("Helvetica", "Helvetica-Bold")):
    from reportlab.lib import colors
    st_ = [("FONTSIZE", (0, 0), (-1, -1), fs), ("FONTNAME", (0, 0), (-1, -1), fonts[0]), ("FONTNAME", (0, 0), (-1, 0), fonts[1]),
           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(S("pdf_head_bg"))), ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(S("pdf_head_fg"))),
           ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#9aa5a0")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
           ("TOPPADDING", (0, 0), (-1, -1), rowpad), ("BOTTOMPADDING", (0, 0), (-1, -1), rowpad),
           ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2)]
    if istot:   # TOTAL row: bold, coloured, thicker line above
        st_ += [("FONTNAME", (0, -1), (-1, -1), _fx(fonts, 5, fonts[1])), ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor(S("pdf_tot_bg"))),
                ("TEXTCOLOR", (0, -1), (-1, -1), colors.HexColor(S("pdf_tot_fg"))), ("LINEABOVE", (0, -1), (-1, -1), 1.0, colors.HexColor(S("pdf_tot_fg")))]
    return st_


def _tfonts(family=None, style="Regular"):
    """(text font, heading font, figures font, heading size scale, figures bold font, text bold font) - chosen in Settings."""
    body, bold = _fonts(family or S("tb_font") or "Helvetica", style)
    hf = S("th_font")
    hb = _fonts(hf, "Regular")[1] if hf and hf != "Same as text" else bold
    nm = S("tn_font")
    nf, nfb = _fonts(nm, "Regular") if nm and nm != "Same as text" else (None, None)
    try:
        hr = max(0.5, min(3.0, float(S("th_scale") or 100) / 100))
    except (TypeError, ValueError):
        hr = 1.0
    return body, hb, nf, hr, nfb, bold


def _tlook(cl, rep_, istot, fs, fonts):
    """Style commands: heading size, text colour of the rows, font of the figures."""
    cmds = []
    hr = _fx(fonts, 3, 1.0)
    if abs(hr - 1.0) > 0.01:
        cmds.append(("FONTSIZE", (0, rep_ - 1), (-1, rep_ - 1), fs * hr))
    last = len(cl) - 1
    b_end = last - 1 if istot else last
    if b_end >= rep_:
        cmds.append(("TEXTCOLOR", (0, rep_), (-1, b_end), _hexc("tb_color", "#000000")))
    nf = _fx(fonts, 2)
    if nf:
        for r in range(rep_, len(cl)):
            for c_, v in enumerate(cl[r]):
                if isinstance(v, str) and _NUMRE.match(v):
                    cmds.append(("FONTNAME", (c_, r), (c_, r), _fx(fonts, 4, nf) if (istot and r == last) else nf))
    return cmds


PAY_GROUPS = [
    ("Employee Details", ["Code", "Name", "Join Date", "Iqama ID", "Passport No", "Company", "Section", "Sponsor", "Labour", "Pay",
                          "Mode", "Monthly Basic", "Hr Rate", "OT Rate"]),
    ("Attendance Details", ["Days", "Leave", "Return", "Absent", "No Work", "Normal Hrs", "OT Hrs", "Wknd Hrs", "Hol Hrs", "Total Hrs"]),
    ("Salary Details", ["Basic", "Food", "Sp. Allow", "Other Allow", "OT Pay", "Wknd OT", "Hol Pay", "Ex Days", "Ex.hrs Pay",
                        "Bonus", "Advance", "Ab. Ded", "Deduction", "Net", "Net Amt."]),
    ("Remarks", ["Bank", "Cash", "Employee Signature", "Emp. Finger", "W.Place"])]
_PGROUP = {c: g for g, cs in PAY_GROUPS for c in cs}


_PSPEC = set(PAY_GROUPS[1][1]) | set(PAY_GROUPS[2][1]) | {"Bank", "Cash"}


def _is_pay(names):
    """A payroll sheet - also when only SOME of its columns are printed / shown (custom print)."""
    nm = set(map(str, names))
    return bool(nm & {"Basic", "Net", "Net Amt."}) and len(nm & _PSPEC) >= 3


def _pay_groups(cl, tot_row, fonts, wid=None, fs=7):
    """Payroll / salary sheet: a band 'Employee Details | Attendance Details | Salary Details | Remarks' above the column headings,
    a box around each group and the TOTAL label centred over the left-hand columns. Returns (rows, extra style commands, repeatRows)."""
    names = list(cl[0])
    if not _is_pay(names):
        return cl, [], 1
    from reportlab.lib import colors
    box = colors.HexColor(S("pdf_head_fg"))
    n = len(names)
    band = [""] * n
    cmds = []
    sl = names[0] == "S/L"
    j = 1 if sl else 0
    if sl:                                      # S/L stands tall over both heading rows
        band[0], cl[0][0] = "S/L", ""
        cmds += [("SPAN", (0, 0), (0, 1)), ("VALIGN", (0, 0), (0, 1), "MIDDLE"), ("ALIGN", (0, 0), (0, 1), "CENTER")]
    while j < n:
        g = _PGROUP.get(names[j])
        k = j
        while k + 1 < n and _PGROUP.get(names[k + 1]) == g:
            k += 1
        if g:
            gw = sum(wid[j:k + 1]) - 4 if wid else 1e9
            from reportlab.pdfbase.pdfmetrics import stringWidth as sw_
            band[j] = next((t_ for t_ in (g, g.split()[0], g[:4] + ".") if sw_(t_, fonts[1], fs + 2.5) <= gw), "")   # long name -> shorter one
            cmds += [("SPAN", (j, 0), (k, 0)), ("ALIGN", (j, 0), (k, 0), "CENTER")]
        cmds.append(("BOX", (j, 0), (k, -1), 1.0, box))
        j = k + 1
    cmds += [("BOX", (0, 0), (0, -1), 1.0, box), ("FONTSIZE", (0, 0), (-1, 0), fs + 2.5),
             ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor(S("pdf_head_bg"))), ("TEXTCOLOR", (0, 0), (-1, 1), colors.HexColor(S("pdf_head_fg"))),
             ("FONTNAME", (0, 0), (-1, 1), fonts[1]), ("LINEBELOW", (0, 0), (-1, 0), 0.8, box), ("LINEBELOW", (0, 1), (-1, 1), 1.0, box)]
    if tot_row is not None:                     # 'TOTAL (n)' centred over the label columns (up to the first total figure)
        lab = next((str(v) for v in tot_row if str(v).startswith("TOTAL")), "TOTAL")
        kk = next((i for i, v in enumerate(tot_row) if i > 0 and str(v) not in ("", "nan") and not str(v).startswith("TOTAL")), 0)
        if kk > 1:
            cl[-1][:kk] = [lab] + [""] * (kk - 1)
            cmds += [("SPAN", (0, len(cl)), (kk - 1, len(cl))), ("ALIGN", (0, len(cl)), (kk - 1, len(cl)), "CENTER")]
    return [band] + cl, cmds, 2


def _pdf_data(df, cap=40):
    fmt = lambda v: "" if pd.isna(v) else (f"{v:,.2f}" if isinstance(v, float) else str(v))
    return [[_ar(str(c)) for c in df.columns]] + [[_ar(fmt(v)[:cap]) for v in row] for row in df.itertuples(index=False)]


_RED_COLS = ("Net", "Net Amt.", "Bank", "Cash")      # more than 1 absent day: these amounts are red + bold


def _red_rows(d):
    """Positions (0-based, TOTAL row excluded) of the payroll lines with more than 1 absent day -> their Net is marked red."""
    if "Absent" not in d.columns or not ({"Net", "Net Amt."} & set(d.columns)):
        return []
    ab = pd.to_numeric(d["Absent"], errors="coerce").fillna(0).tolist()
    return [i for i, (v, row) in enumerate(zip(ab, d.itertuples(index=False))) if v > 1 and not any(str(x).startswith("TOTAL") for x in row)]


def _red_pdf(d, data, rep_, fonts=None):
    from reportlab.lib import colors
    off = rep_ - 1 if rep_ > 1 else 0
    out = []
    for i in _red_rows(d):
        r = i + 1 + off
        for nm_ in _RED_COLS:
            if nm_ in data[0]:
                ci = data[0].index(nm_)
                out.append(("TEXTCOLOR", (ci, r), (ci, r), colors.HexColor("#d00000")))
                out.append(("FONTNAME", (ci, r), (ci, r), fonts[1] if fonts else "Helvetica-Bold"))
    return out


def _pcanvas(m, textf, fn="Helvetica", sz=6.5, col=None):
    """Canvas class that writes 'Page 1 of 4' style footers: pages are held back until the total page count is known."""
    from reportlab.pdfgen import canvas as _cv

    class _NC(_cv.Canvas):
        def __init__(s, *a, **k):
            _cv.Canvas.__init__(s, *a, **k)
            s._pg = []

        def showPage(s):
            s._pg.append(dict(s.__dict__))
            s._startPage()

        def save(s):
            n = len(s._pg)
            for i, st in enumerate(s._pg, 1):
                s.__dict__.update(st)
                s.saveState()
                if col is not None:
                    s.setFillColor(col)
                _cstr(s, m, 8, textf(i, n), fn, sz)
                s.restoreState()
                _cv.Canvas.showPage(s)
            _cv.Canvas.save(s)
    return _NC


def _doc2(b, ps, m, first_top, later_top, cb, bottom=None):
    """A document whose FIRST page starts higher (the title sits level with the logo) while later pages keep the room under the logo."""
    from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate
    bottom = m if bottom is None else bottom
    doc = BaseDocTemplate(b, pagesize=ps, leftMargin=m, rightMargin=m, topMargin=later_top, bottomMargin=bottom)
    mk = lambda i, top: PageTemplate(id=i, frames=[Frame(m, bottom, ps[0] - 2 * m, ps[1] - top - bottom, id=i + "f")], onPage=cb)
    doc.addPageTemplates([mk("first", first_top), mk("later", later_top)])
    return doc


_WRAPC = ("W.Place", "Sponsor")      # columns whose text goes onto several lines (W.Place: "W." above "Place"; Sponsor: English above, Arabic below)


def _sp_split(t):
    """Sponsor text -> (English part, Arabic part)."""
    toks = str(t).split()
    return " ".join(w for w in toks if not _AR_RE.search(w)).strip(" .-"), " ".join(w for w in toks if _AR_RE.search(w))


def _wrap_words(text, width, fs, fn):
    out, cur = [], ""
    for w in text.split():
        t_ = (cur + " " + w).strip()
        if cur and _sw(_ar(t_), fn, fs) > width:
            out.append(cur)
            cur = w
        else:
            cur = t_
    return out + ([cur] if cur else [])


def _sp_markup(t, width, fs, fn):
    en, ar = _sp_split(t)
    return "<br/>".join([html.escape(x) for x in _wrap_words(en, width, fs, fn)] + [_arp(x) for x in _wrap_words(ar, width, fs, fn)])


def _wrap_fit(data, raw, wj, cap=9, hw=True):
    """Copy of the table data where each wrapping column holds only a short sample, so the column gets a narrow width."""
    fitd = [r_[:] for r_ in data]
    if hw:                                                                 # headings are split into one word per line: width = longest word
        for j, h_ in enumerate(data[0]):
            fitd[0][j] = max(h_.split() or [""], key=len)
    for j in wj:
        for k, r_ in enumerate(fitd[1:]):
            v = str(raw[j][k])
            if data[0][j] == "W.Place":
                r_[j] = max(v.replace("W.Place", "Place").split() or [""], key=len)
            else:
                en, ar = _sp_split(v)
                cand = [en[:18 if cap >= 4 else 28 if cap == 3 else 60]] + en.split() + [_ar(w) for w in ar.split()]
                r_[j] = max(cand, key=lambda x: _sw(x, "Helvetica", 1))
        if data[0][j] == "W.Place":
            fitd[0][j] = "Place"                                           # the heading is split 'W.' / 'Place'
    return fitd


def _nat_w(data, fs, fonts, bold_last=False):
    """Total width every column needs at font size fs (no squeezing)."""
    n = len(data[0])
    bold = lambda j: j == 0 or (bold_last and j == len(data) - 1)
    return sum(max(_sw(r_[i], fonts[1] if bold(j) else fonts[0], 1) for j, r_ in enumerate(data)) * fs + 5 for i in range(n))


def _wrap_back(c0, data, wj):
    """The real column names back into the heading row (the sample text only decided the width)."""
    c0[0] = list(data[0])
    return c0


def _hdr_wrap(cl, rep_, extra):
    """Column headings: centred in the cell (horizontally and vertically)."""
    extra.append(("ALIGN", (0, rep_ - 1), (-1, rep_ - 1), "CENTER"))
    extra.append(("VALIGN", (0, rep_ - 1), (-1, rep_ - 1), "MIDDLE"))


def _wrap_fill(cl, rep_, wj, raw, wid, fs, fonts, istot):
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph
    wp_ = ParagraphStyle("wp", fontName=fonts[0], fontSize=fs, leading=fs + 1.5)
    for j in wj:
        isw = cl[rep_ - 1][j] == "W.Place"
        if isw:
            cl[rep_ - 1][j] = "W.\nPlace"
        for k, v in enumerate(raw[j]):
            if istot and k == len(raw[j]) - 1:
                continue
            v = "" if v is None or (isinstance(v, float) and v != v) else str(v)
            cl[rep_ + k][j] = Paragraph(_arp(v).replace("W.Place", "W.<br/>Place") if isw else _sp_markup(v, wid[j] - 5, fs, fonts[0]), wp_)


def df_pdf(df, title, hdr=""):
    """One landscape page whenever possible; every column is as wide as its text, nothing overlaps."""
    from reportlab.lib.pagesizes import A3, A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    df = fmt_dates(df)
    data = _pdf_data(df)
    istot = len(data) > 1 and any(c.startswith("TOTAL") for c in data[-1])
    appr, m = getattr(hdr, "appr", []), 16
    bottom = m + 46                       # room kept for the Prepared by / Approved by line under the table
    lg = _logo()
    off = lg[2] + 4 if lg else 0
    fonts = _tfonts()
    tbs = float(S("tb_size") or 0)
    wj0 = [i for i, h_ in enumerate(data[0]) if h_ in _WRAPC]
    raw = {j: df.iloc[:, j].tolist() for j in wj0}
    wj = wj0
    fitd = _wrap_fit(data, raw, wj, 9, False)
    for ps in ([landscape(A4)] if len(df.columns) <= 14 else []) + [landscape(A3)]:
        fs, wid = _pdf_fit(fitd, ps[0], ps[1], m, 112 + off, fs_max=tbs if tbs > 0 else 8.0, bottom=bottom, fonts=fonts, bold_last=istot)
        if fs >= 6:
            break
    cl, extra, rep_ = _pay_groups(_wrap_back(_pdf_clip(fitd, wid, fs, fonts, istot), data, wj), data[-1] if istot else None, fonts, wid, fs)
    _hdr_wrap(cl, rep_, extra)
    if wj:
        _wrap_fill(cl, rep_, wj, raw, wid, fs, fonts, istot)
    t = Table(cl, colWidths=wid, repeatRows=rep_)
    t.setStyle(TableStyle(_pdf_style(fs, istot, 1.5, fonts) + extra + _tlook(cl, rep_, istot, fs, fonts) + _red_pdf(df, data, rep_, fonts) + _astyle(cl, rep_, istot)))
    sty = getSampleStyleSheet()
    sm = ParagraphStyle("sm", parent=sty["Normal"], fontSize=6.5, leading=8.5)
    ctr = ParagraphStyle("ctr", parent=sty["Normal"], fontName="Helvetica-Bold", fontSize=11, leading=14, alignment=1)
    nrows = len(df) - (1 if istot else 0)

    def foot(c, d):
        _draw_logo(c, ps[0], ps[1], m, lg)
        pass                                                                          # the bottom-left line 'Page n of N | Printed | rows' comes from _pcanvas
    from reportlab.platypus import NextPageTemplate
    if hasattr(hdr, "kofil"):      # company name, Sponsor and month centred at the top, the other filters on the left
        (f1, z1, c1), (f2, z2, c2), (f3, z3, c3) = _hl(1, 12.5), _hl(2, 10), _hl(3, 9)
        head_ = [Paragraph(_arp(hdr.co), ParagraphStyle("hc", parent=ctr, fontName=f1, fontSize=z1, leading=z1 * 1.2, textColor=c1)),
                 Paragraph(f"Sponsor: {_arp(hdr.kofil)}", ParagraphStyle("hs", parent=ctr, fontName=f2, fontSize=z2, leading=z2 * 1.2, textColor=c2))]
        if getattr(hdr, "month", ""):
            head_.append(Paragraph(_arp(hdr.month), ParagraphStyle("hm", parent=ctr, fontName=f3, fontSize=z3, leading=z3 * 1.2, textColor=c3)))
        head_ += [Spacer(1, 1)] + [Paragraph(_arp(x), sm) for x in getattr(hdr, "left", [])]
    else:
        head_ = [Paragraph(f"<b>{S('company')} - {title}</b>", ParagraphStyle("h", parent=sty["Title"], fontSize=14, leading=16, spaceAfter=2)),
                 Paragraph(_arp(str(hdr)), sm)]
    b = io.BytesIO()
    _doc2(b, ps, m, m + 4, m + off, foot).build([NextPageTemplate("later"),
        *head_, Spacer(1, 0), t, Spacer(1, 8), _sign_block(sum(wid), appr)],
        canvasmaker=_pcanvas(m, lambda i_, n_: f"Page {i_} of {n_}   |   Printed {dmy(today())}  |  {nrows} rows"))
    return b.getvalue()


def _wrap_left(lines, width, fs=6.5):
    """The small filter lines: a line that is wider than the free space continues on the next line (split at the commas)."""
    out = []
    for ln in lines:
        cur = ""
        for part in ln.split(", "):
            t_ = part if not cur else cur + ", " + part
            if cur and _sw(_ar(t_), "Helvetica", fs) > width:
                out.append(cur + ",")
                cur = part
            else:
                cur = t_
        out.append(cur)
    return out


def df_pdf_custom(df, cols, rowh, hdr, title, paper="A4", fit=False, family="Helvetica", style="Regular", fsize=0):
    """Only the chosen columns, your row height / font / size, a header on EVERY page (client company big + bold, kofil bold,
    'For the month of ...'; period / section / labour / pay type at the top left) and 'Approved by' at the bottom right."""
    from reportlab.lib.pagesizes import A3, A4, landscape
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Table, TableStyle
    d = fmt_dates(df)
    istot = len(d) > 0 and any(str(v).startswith("TOTAL") for v in d.iloc[-1].tolist())
    data = _pdf_data(d[[c for c in d.columns if c in cols]], 30)
    if istot and not any(c.startswith("TOTAL") for c in data[-1]):   # the label column was not chosen: label the row anyway
        lab_ = next((str(v) for v in d.iloc[-1].tolist() if str(v).startswith("TOTAL")), "TOTAL")      # 'TOTAL (n)' with the head-count
        ch_ = [c for c in d.columns if c in cols]
        i0 = next((i for i, c in enumerate(data[-1]) if c == "" and ch_[i] != "S/L"), 0)
        data[-1][i0] = lab_ if data[-1][i0] == "" else lab_ + " " + data[-1][i0]
    W, H = landscape(A3 if paper == "A3" else A4)
    appr, m, top = getattr(hdr, "appr", []), 18, 96
    lg = _logo()
    off = lg[2] + 9 if lg else 0
    up = max(int(off * 0.6), off - 8)     # the title lines start on the same top line as the logo, not under it
    top += off - int(up * 0.7) - 32      # table / form starts higher (the small left-hand lines need less room)
    bottom = m + 46                       # room kept for the Prepared by / Approved by line under the table
    fonts = _tfonts(None if family == "Helvetica" else family, style)
    if fsize <= 0 and float(S("tb_size") or 0) > 0:
        fsize = float(S("tb_size"))                   # size from Settings when the print window leaves it on automatic
    if fit:
        rowh = max(8, min(rowh, (H - top - bottom) / len(data)))
    auto = min(11.0, max(4.5, rowh * 0.5))
    hw_ = rowh >= 2 * (auto + 1.5) + 2                         # rows tall enough for two lines
    wj0 = [i for i, h_ in enumerate(data[0]) if h_ in _WRAPC] if hw_ else []
    dcol = [c for c in d.columns if c in cols]
    raw = {j: d[dcol[j]].tolist() for j in wj0}
    wj = wj0
    fitd = _wrap_fit(data, raw, wj, int((rowh - 2) / (auto + 1.5)), False)
    fs, wid = _pdf_fit(fitd, W, H, m, top, fsize if fsize > 0 else auto, check_h=False, fonts=fonts, fixed=fsize > 0, bold_last=istot)
    cl, extra, rep_ = _pay_groups(_wrap_back(_pdf_clip(fitd, wid, fs, fonts, istot), data, wj), data[-1] if istot else None, fonts, wid, fs)
    _hdr_wrap(cl, rep_, extra)
    if wj and rowh >= 2 * (fs + 1.5) + 2:
        _wrap_fill(cl, rep_, wj, raw, wid, fs, fonts, istot)
    t = Table(cl, colWidths=wid, rowHeights=[max(rowh, fs + 6) if (rep_ == 2 and i_ == 0) else rowh for i_ in range(len(cl))], repeatRows=rep_)
    t.setStyle(TableStyle(_pdf_style(fs, istot, 0, fonts) + extra + _tlook(cl, rep_, istot, fs, fonts) + _red_pdf(d, data, rep_, fonts) + _astyle(cl, rep_, istot)))
    hl1, hl2, hl3 = _hl(1, 17), _hl(2, 10), _hl(3, 9)
    lines = [(getattr(hdr, "co", "All"),) + hl1, (f"Sponsor: {getattr(hdr, 'kofil', 'All')}",) + hl2, (getattr(hdr, "month", ""),) + hl3]

    def head(c, doc):
        c.saveState()
        _draw_logo(c, W, H, m, lg)
        y = H - 26 - off + up
        for txt, fn, sz, col in lines:
            while sz > 7 and _sw(_ar(txt), fn, sz) > W - 360:
                sz -= 0.5
            c.setFillColor(col)
            _cstr(c, W / 2, y, txt, fn, sz, "c")
            y -= sz + 5
        c.setFillColorRGB(0, 0, 0)
        for i, ln in enumerate(_wrap_left(getattr(hdr, "left", [str(hdr)]), max(150, (W - 360) / 2 - m))):
            _cstr(c, m, H - 20 - off - i * 8.5, ln, "Helvetica", 6.5)
        c.restoreState()

    b = io.BytesIO()
    doc = BaseDocTemplate(b, pagesize=(W, H), leftMargin=m, rightMargin=m, topMargin=top, bottomMargin=m)
    doc.addPageTemplates([PageTemplate(frames=[Frame(m, m, W - 2 * m, H - top - m, id="f", leftPadding=0,
                                                      rightPadding=0, topPadding=0, bottomPadding=0)], onPage=head)])
    from reportlab.platypus import Spacer
    nr_ = len(d) - (1 if istot else 0)
    doc.build([t, Spacer(1, 8), _sign_block(sum(wid), appr)],
              canvasmaker=_pcanvas(m, lambda i_, n_: f"Page {i_} of {n_}   |   Printed {dmy(today())}  |  {nr_} rows"))
    return b.getvalue()


def _csv_bytes(df):
    """CSV; a payroll sheet gets the same two heading lines as print / Excel (group band, then the column names)."""
    if not _is_pay(df.columns):
        return df.rename(columns=lambda c_: str(c_).replace("\n", " ")).to_csv(index=False).encode("utf-8-sig")      # day header: '11-21 Sat' on ONE line in CSV
    import csv
    cols = list(df.columns)
    band, prev = [], None
    for c in cols:
        g = "S/L" if c == "S/L" else _PGROUP.get(c, "")
        band.append(g if g != prev else "")
        prev = g
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(band)
    w.writerow(["" if c == "S/L" else c for c in cols])
    for row in df.itertuples(index=False):
        w.writerow(["" if (isinstance(v, float) and v != v) else v for v in row])
    return buf.getvalue().encode("utf-8-sig")


def pay_xlsx(df, title, hdr):
    """Excel sheet with the same layout as the printed payroll: Employee / Attendance / Salary / Remarks bands, boxes, TOTAL row."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as L
    d = fmt_dates(df)
    cols = list(d.columns)
    n = len(cols)
    istot = len(d) > 0 and str(d.iloc[-1, 1 if cols[0] == "S/L" and n > 1 else 0]).upper().startswith("TOTAL")
    wb = Workbook()
    ws = wb.active
    ws.title = "Payroll"
    thin, med = Side(style="thin", color="666666"), Side(style="thin", color="000000")
    fill = lambda h: PatternFill("solid", fgColor=h.lstrip("#"))
    head_f, tot_f = fill(S("pdf_head_bg")), fill(S("pdf_tot_bg"))
    r0 = 1
    for txt, sz in ((f"{getattr(hdr, 'co', '') or S('company')} - {title}", 14), (f"Sponsor: {getattr(hdr, 'kofil', 'All')}   {getattr(hdr, 'month', '')}", 11)):
        ws.merge_cells(start_row=r0, start_column=1, end_row=r0, end_column=n)
        c = ws.cell(r0, 1, txt)
        c.font, c.alignment = Font(bold=True, size=sz), Alignment(horizontal="center")
        r0 += 1
    pay = _is_pay(cols)                       # payroll: group bands above the headings; other tables: plain headings
    g_row, h_row = (r0 + 1, r0 + 2) if pay else (r0 + 1, r0 + 1)
    sl = cols[0] == "S/L"
    j = 2 if sl else 1
    if sl and pay:
        ws.merge_cells(start_row=g_row, start_column=1, end_row=h_row, end_column=1)
        ws.cell(g_row, 1, "S/L")
    while pay and j <= n:
        g = _PGROUP.get(cols[j - 1])
        k = j
        while k < n and _PGROUP.get(cols[k]) == g:
            k += 1
        if g:
            ws.merge_cells(start_row=g_row, start_column=j, end_row=g_row, end_column=k)
            ws.cell(g_row, j, g)
        j = k + 1
    for ci, name in enumerate(cols, 1):
        if not (sl and ci == 1 and pay):
            ws.cell(h_row, ci, name)
    for rr in (g_row, h_row):
        for ci in range(1, n + 1):
            c = ws.cell(rr, ci)
            c.font, c.fill, c.alignment = Font(bold=True, color=S("pdf_head_fg").lstrip("#")), head_f, Alignment(horizontal="center", vertical="center", wrap_text=True)
    if pay:                                   # group names: bigger, bold
        for ci in range(1, n + 1):
            c = ws.cell(g_row, ci)
            c.font = Font(bold=True, size=13, color=S("pdf_head_fg").lstrip("#"))
        ws.row_dimensions[g_row].height = 22
    first = h_row + 1
    for ri, row in enumerate(d.itertuples(index=False), first):
        for ci, v in enumerate(row, 1):
            if isinstance(v, float) and v != v:
                v = None
            elif hasattr(v, "item"):
                v = v.item()
            c = ws.cell(ri, ci, v)
            if isinstance(v, float):
                c.number_format = "#,##0.00"
    last = first + len(d) - 1
    for i_ in _red_rows(d):                    # more than 1 absent day: Net, Bank, Cash in red + bold
        for nm_ in _RED_COLS:
            if nm_ in cols:
                ws.cell(first + i_, cols.index(nm_) + 1).font = Font(bold=True, color="D00000")
    for ri in range(g_row, last + 1):
        for ci in range(1, n + 1):
            ws.cell(ri, ci).border = Border(left=thin, right=thin, top=thin, bottom=thin)
    if pay:                                   # thick horizontal lines under the group names and under the headings
        for ci in range(1, n + 1):
            for rr in (g_row, h_row):
                c = ws.cell(rr, ci); b = c.border
                c.border = Border(left=b.left, right=b.right, top=b.top, bottom=Side(style="thin", color="000000"))
    if istot:
        tr = ws.cell(last, 1 if cols[0] != "S/L" else 2).value
        lab = next((str(v) for v in d.iloc[-1].tolist() if str(v).startswith("TOTAL")), "TOTAL")
        kk = next((i + 1 for i, v in enumerate(d.iloc[-1].tolist()) if i > 0 and str(v) not in ("", "nan") and not str(v).startswith("TOTAL")), 0)
        if kk > 2:
            for ci in range(1, kk):
                ws.cell(last, ci).value = None
            ws.merge_cells(start_row=last, start_column=1, end_row=last, end_column=kk - 1)
            ws.cell(last, 1, lab).alignment = Alignment(horizontal="center")
        for ci in range(1, n + 1):
            c = ws.cell(last, ci)
            c.font, c.fill = Font(bold=True, color=S("pdf_tot_fg").lstrip("#")), tot_f
    # medium box round every group
    j = 2 if sl else 1
    spans = [(1, 1)] if sl else []
    while pay and j <= n:
        g = _PGROUP.get(cols[j - 1])
        k = j
        while k < n and _PGROUP.get(cols[k]) == g:
            k += 1
        spans.append((j, k))
        j = k + 1
    if not pay:
        spans = [(1, n)]
    for a_, b_ in spans:
        for ri in range(g_row, last + 1):
            for ci in (a_, b_):
                c = ws.cell(ri, ci)
                b = c.border
                c.border = Border(left=med if ci == a_ else b.left, right=med if ci == b_ else b.right,
                                  top=med if ri == g_row else b.top, bottom=med if ri == last else b.bottom)
        for ci in range(a_, b_ + 1):
            c = ws.cell(g_row, ci); b = c.border
            c.border = Border(left=b.left, right=b.right, top=med, bottom=b.bottom)
            c = ws.cell(last, ci); b = c.border
            c.border = Border(left=b.left, right=b.right, top=b.top, bottom=med)
    for ci, name in enumerate(cols, 1):
        w = max([len(str(name))] + [len(f"{v:,.2f}") if isinstance(v, float) and v == v else len(str(v)) for v in d.iloc[:, ci - 1].head(300)])
        ws.column_dimensions[L(ci)].width = min(max(w + 2, 5), 28)
    ws.freeze_panes = ws.cell(first, 4 if sl else 3)
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    fr = last + 2
    ws.cell(fr, 1, "Prepared by").font = Font(size=9)
    ws.cell(fr + 1, 1, str(S("prepared_by") or "")).font = Font(bold=True)
    for k_, (spn_, name_) in enumerate(getattr(hdr, "appr", [])):
        col = max(n - 2 - 4 * k_, 3)
        ws.cell(fr, col, "Approved by" + (f" ({spn_})" if len(getattr(hdr, "appr", [])) > 1 else "")).font = Font(size=9)
        ws.cell(fr + 1, col, name_).font = Font(bold=True)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def download(df, name, hdr="", uid=""):
    df = add_total(df)
    if not isinstance(hdr, Hdr):
        hdr = Hdr(str(hdr))
    hdr.appr = approvers(hdr, df)
    c = st.columns([1, 1.3, 1.3, 1.4, 5])
    try:
        c[3].download_button("⬇ Excel (sheet)" if _is_pay(df.columns) else "⬇ Excel", pay_xlsx(df, name.replace("_", " "), hdr),
                             f"{name}_{today()}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             key="xl_" + name + uid, on_click=_act, args=("Download Excel", f"{name} | {hdr} | {len(df) - 1} rows", name))
    except Exception:
        c[3].caption("Excel: pip install openpyxl")
    c[0].download_button("⬇ CSV", _csv_bytes(df), f"{name}_{today()}.csv", "text/csv", key="csv_" + name + uid,
                         on_click=_act, args=("Download CSV", f"{name} | {hdr} | {len(df) - 1} rows", name))
    try:
        c[1].download_button("⬇ PDF (print)", df_pdf(df, name.replace("_", " "), hdr), f"{name}_{today()}.pdf",
                             "application/pdf", key="pdf_" + name + uid, on_click=_act, args=("Print / PDF", f"{name} | {hdr} | {len(df) - 1} rows", name))
    except ImportError:
        c[1].caption("pip install reportlab")
        return
    if c[2].checkbox("🖨 Custom print", key="cp_" + name + uid):
        cc = st.columns([5, 1.2, 1, 1.4])
        cols = cc[0].multiselect("Columns to print (only these are printed)", list(df.columns), default=list(df.columns),
                                 key="cpc_" + name + uid)
        rh = cc[1].number_input("Row height (px)", 8, 300, 22, key="cph_" + name + uid)
        paper = cc[2].selectbox("Paper", ["A4", "A3"], key="cpp_" + name + uid)
        fit = cc[3].checkbox("Fit on one page", key="cpf_" + name + uid)
        c2 = st.columns([1.3, 1.3, 1.6, 4])
        fam = c2[0].selectbox("Font", font_families(), key="cpfa_" + name + uid)
        sty = c2[1].selectbox("Font style", STYLES, key="cpst_" + name + uid)
        fsz = c2[2].number_input("Font size (px, 0 = auto)", 0.0, 40.0, 0.0, 0.5, key="cpfs_" + name + uid)
        st.download_button("⬇ Custom PDF", df_pdf_custom(df, cols, rh, hdr, name.replace("_", " "), paper, fit, fam, sty, fsz),
                           f"{name}_custom_{today()}.pdf", "application/pdf", key="cpd_" + name + uid,
                           on_click=_act, args=("Custom print PDF", f"{name} | {hdr} | columns: {len(cols)}", name))


# ---------------- Kofil / Sponsor-wise summary (own design: company name + month on top, Company / Out labour bands, TOTAL row)
_KH, _KT = "#92CDDC", "#31859C"            # heading fill / big title colour
_KCOLS = ["S/L", "Sponsor Name", "Com. Person", "Com. Cash", "Com. Bank", "Com. Sub Total",
          "Out Person", "Out Cash", "Out Bank", "Out Sub Total", "Total Salary"]
_KHEAD = ["SL.NO", "SPONSOR NAME", "COM. PERSON", "CASH", "BANK", "COM. SUB TOTAL", "OUT PERSON", "CASH", "BANK", "OUT SUB TOTAL",
          "TOTAL SALARY"]
_KGRP = [(0, 0), (1, 1), (2, 5), (6, 9), (10, 10)]          # column groups, each one gets its own box


def kofil_df(p, names=()):
    """One row per sponsor / kofil (every sponsor is listed, also those with no salary) + a TOTAL row."""
    allsp = q("SELECT name FROM sponsors ORDER BY id")["name"].tolist()
    if names:
        allsp = [n for n in allsp if n in set(names)]
    have = [x for x in p.Sponsor.dropna().unique().tolist() if x not in allsp] if len(p) else []
    rows = []
    for i, k in enumerate(allsp + have, 1):
        x = p[p.Sponsor == k] if len(p) else p
        c_, o_ = (x[x.Labour == "Company"], x[x.Labour == "Outside"]) if len(x) else (x, x)
        g = (lambda d, c: float(d[c].sum()) if len(d) else 0.0)
        rows.append({"S/L": str(i), "Sponsor Name": k, "Com. Person": int(c_.Code.nunique()) if len(c_) else 0, "Com. Cash": g(c_, "Cash"),
                     "Com. Bank": g(c_, "Bank"), "Com. Sub Total": g(c_, "Net"),
                     "Out Person": int(o_.Code.nunique()) if len(o_) else 0, "Out Cash": g(o_, "Cash"), "Out Bank": g(o_, "Bank"),
                     "Out Sub Total": g(o_, "Net"), "Total Salary": g(x, "Net")})
    rows = [r for r in rows if r["Com. Person"] or r["Out Person"] or abs(r["Total Salary"]) >= 0.005 or abs(r["Com. Sub Total"]) >= 0.005
            or abs(r["Out Sub Total"]) >= 0.005]                      # a sponsor with no salary is not listed
    for i, r in enumerate(rows, 1):
        r["S/L"] = str(i)
    d = pd.DataFrame(rows, columns=_KCOLS)
    if d.empty:
        return d
    t = {c: d[c].sum() for c in _KCOLS[2:11]}
    t.update({"S/L": "", "Sponsor Name": "TOTAL"})
    return pd.concat([d, pd.DataFrame([t])], ignore_index=True)[_KCOLS]


def _kmonth(hdr):
    m = str(getattr(hdr, "month", "") or "")
    mm = re.match(r"(?i)for the month of\s+(.+?)-(\d{4})$", m)
    return f"For the Month of  {mm.group(1)} - {mm.group(2)}" if mm else m.replace("For the month of", "For the Month of")


def _kinfo(hdr):
    """The filter text in two short lines (company is left out - it is the big title)."""
    h = list(getattr(hdr, "left", []) or [])
    if len(h) < 2:
        return [str(hdr), ""]
    return [f"{h[0]}   |   Sponsor: {getattr(hdr, 'kofil', 'All')}", h[1]]


_KSUB = "Company & Out Labour Salary Summary"


def _ktitle(hdr):
    c = str(getattr(hdr, "co", "") or "")
    return (S("company") if c in ("", "All") else c).upper()


def _kfmt(v, c):
    if c in ("Out Person", "Com. Person"):
        return str(int(v)) if v == v and v is not None else "0"
    if c in ("S/L", "Sponsor Name"):
        return str(v)
    return "0" if (v is None or v != v or abs(float(v)) < 0.005) else f"{float(v):,.2f}"


def _kofil_html(d, hdr):
    hf = "#000000"
    th = f"background:{_KH};color:#000;font-weight:800;text-align:center;border:1px solid {hf};padding:4px 6px;"
    h1 = (f'<th rowspan="2" style="{th}">SL.NO</th><th rowspan="2" style="{th}">SPONSOR NAME</th>'
          f'<th colspan="4" style="{th}font-size:14px">COMPANY LABOUR SALARY</th><th colspan="4" style="{th}font-size:14px">OUT LABOUR SALARY</th>'
          f'<th rowspan="2" style="{th}">TOTAL SALARY</th>')
    h2 = "".join(f'<th style="{th}">{html.escape(x)}</th>' for x in _KHEAD[2:10])
    ends = {a for a, _ in _KGRP}, {b for _, b in _KGRP}
    last = len(d) - 1
    rows = []
    for ri, r in enumerate(d.itertuples(index=False)):
        tot = ri == last
        tds = ""
        for ci, (c, v) in enumerate(zip(_KCOLS, r)):
            st_ = ("border-left:1px solid #000;" if ci in ends[0] else "") + ("border-right:1px solid #000;" if ci in ends[1] else "")
            st_ += "text-align:center;" if c in ("S/L", "Com. Person", "Out Person") or (tot and c == "Sponsor Name") else \
                   ("" if c == "Sponsor Name" else "text-align:right;")
            tds += f'<td style="{st_}">{html.escape(_kfmt(v, c))}</td>'
        rows.append(f'<tr class="kt">{tds}</tr>' if tot else f"<tr>{tds}</tr>")
    css = (f'<style>.kf td{{border:1px solid #9fc3cf;padding:3px 7px;white-space:nowrap}}.kf tr.kt td{{background:{_KH};font-weight:800;'
           f'border-top:1px solid #000;border-bottom:1px solid #000}}.kf tbody tr:last-child td{{border-bottom:1px solid #000}}</style>')
    page = (css + f'<div style="overflow:auto;max-height:640px;background:#fff;border-radius:8px;padding:6px">'
            f'<div style="text-align:center;font-size:26px;font-weight:900;color:{_KT};letter-spacing:.5px">{html.escape(_ktitle(hdr))}</div>'
            f'<div style="text-align:center;font-weight:800;font-size:15px;color:#1F3B4D">{_KSUB}</div>'
            f'<div style="text-align:center;font-weight:700;color:#595959">{html.escape(_kmonth(hdr))}</div>'
            f'<div style="text-align:left;font-size:11px;color:#595959;margin:2px 0 6px">{html.escape(_kinfo(hdr)[0])}<br>{html.escape(_kinfo(hdr)[1])}</div>'
            f'<table class="kf" style="border-collapse:collapse;font-size:13px;width:100%;border:1px solid #000"><thead><tr>{h1}</tr><tr>{h2}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')
    if hasattr(st, "html"):
        st.html(page)
    else:
        st.markdown(page, unsafe_allow_html=True)


def kofil_pdf(d, hdr):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    fonts = _fonts()
    ps, m = landscape(A4), 16
    lg = _logo()
    off = lg[2] + 4 if lg else 0
    sty = getSampleStyleSheet()
    sm = ParagraphStyle("ksm", parent=sty["Normal"], fontSize=8, leading=10)
    nm = ParagraphStyle("kn", parent=sty["Normal"], fontName=fonts[0], fontSize=8.5, leading=10.5)
    cell = lambda v, c: Paragraph(_arp(_kfmt(v, c)), nm) if c == "Sponsor Name" else _kfmt(v, c)
    sub = ["COM.\nPERSON", "CASH", "BANK", "COM. SUB\nTOTAL", "OUT\nPERSON", "CASH", "BANK", "OUT SUB\nTOTAL"]
    data = [["SL.\nNO", "SPONSOR NAME", "COMPANY LABOUR SALARY", "", "", "", "OUT LABOUR SALARY", "", "", "", "TOTAL\nSALARY"],
            ["", ""] + sub + [""]]
    for r in d.itertuples(index=False):
        data.append([cell(v, c) for c, v in zip(_KCOLS, r)])
    W = ps[0] - 2 * m
    ratio = [4.5, 27, 8, 9.5, 9.5, 10.5, 8, 9.5, 9.5, 10.5, 12]
    wid = [W * x / sum(ratio) for x in ratio]
    n, last = len(data), len(data) - 1
    hx = colors.HexColor(_KH)
    ts = [("BACKGROUND", (0, 0), (-1, 1), hx), ("BACKGROUND", (0, last), (-1, last), hx),
          ("FONTNAME", (0, 0), (-1, 1), fonts[1]), ("FONTNAME", (0, last), (-1, last), fonts[1]),
          ("FONTSIZE", (0, 0), (-1, 0), 9.5), ("FONTSIZE", (0, 1), (-1, 1), 8), ("FONTSIZE", (0, 2), (-1, -1), 8.5), ("LEADING", (0, 0), (-1, 1), 10),
          ("FONTNAME", (0, 2), (-1, last - 1), fonts[0]),
          ("ALIGN", (0, 0), (-1, 1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("ALIGN", (2, 2), (-1, -1), "RIGHT"), ("ALIGN", (2, 2), (2, -1), "CENTER"), ("ALIGN", (6, 2), (6, -1), "CENTER"),
          ("ALIGN", (0, 2), (0, -1), "CENTER"), ("ALIGN", (1, last), (1, last), "CENTER"),
          ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#8fb8c6")),
          ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
          ("SPAN", (0, 0), (0, 1)), ("SPAN", (1, 0), (1, 1)), ("SPAN", (2, 0), (5, 0)), ("SPAN", (6, 0), (9, 0)),
          ("SPAN", (10, 0), (10, 1)), ("LINEBELOW", (0, 1), (-1, 1), 1.0, colors.black),
          ("LINEABOVE", (0, last), (-1, last), 1.0, colors.black)]
    for a, b in _KGRP:
        ts.append(("BOX", (a, 0), (b, last), 1.0, colors.black))
    t = Table(data, colWidths=wid, repeatRows=2)
    t.setStyle(TableStyle(ts))
    info = _kinfo(hdr)
    gap = 6                                                 # filter lines sit on the left, level with the company-name line

    def foot(c, dd):
        _draw_logo(c, ps[0], ps[1], m, lg)
        c.saveState()
        c.setFillColor(colors.HexColor("#333333"))
        for k_, ln in enumerate(info):
            _cstr(c, m, ps[1] - m - off - gap - 9 - 9 * k_, ln, fonts[0], 6.5)
        c.restoreState()
    appr = [("", "")]                                    # 'Approved by' label only - no name (several sponsors)
    b = io.BytesIO()
    from reportlab.platypus import NextPageTemplate
    first_top = m + 4                                        # the title block starts level with the logo
    need = m + off + gap + 9 + 9 * len(info)                 # the filter lines under the logo must stay clear of the table
    _doc2(b, ps, m, first_top, m + off + gap, foot).build([NextPageTemplate("later"),
        Paragraph(_arp(_ktitle(hdr)), ParagraphStyle("kt", parent=sty["Title"], fontName=fonts[1], fontSize=24, leading=28,
                                                                        textColor=colors.HexColor(_KT), spaceAfter=0)),
        Paragraph(f"<b>{_KSUB}</b>", ParagraphStyle("ks", parent=sty["Normal"], fontName=fonts[1], fontSize=12, leading=15, alignment=1,
                                                      textColor=colors.HexColor("#1F3B4D"), spaceAfter=1)),
        Paragraph(_arp(_kmonth(hdr)), ParagraphStyle("km", parent=sty["Normal"], fontName=fonts[1], fontSize=10.5,
                                                                         alignment=1, textColor=colors.HexColor("#595959"), spaceAfter=6)),
        Spacer(1, 4 + max(0, need + 4 - (first_top + 64))), t, Spacer(1, 8), _sign_block(sum(wid), appr)],
        canvasmaker=_pcanvas(m, lambda i_, n_: f"Page {i_} of {n_}   |   Printed {dmy(today())}  |  {len(d) - 1} rows", fonts[0], 7.5, colors.HexColor("#555555")))
    return b.getvalue()


def kofil_xlsx(d, hdr):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as L
    wb = Workbook()
    ws = wb.active
    ws.title = "Kofil wise"
    n = len(_KCOLS)
    fill = PatternFill("solid", fgColor=_KH.lstrip("#"))
    thin, blk = Side(style="thin", color="8FB8C6"), Side(style="thin", color="000000")
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
    c = ws.cell(1, 1, _ktitle(hdr))
    c.font, c.alignment = Font(bold=True, size=24, color=_KT.lstrip("#")), Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 36
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n)
    c = ws.cell(2, 1, _KSUB)
    c.font, c.alignment = Font(bold=True, size=13, color="1F3B4D"), Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 20
    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=n)
    c = ws.cell(3, 1, _kmonth(hdr))
    c.font, c.alignment = Font(bold=True, size=11, color="595959"), Alignment(horizontal="center")
    for k_, ln in enumerate(_kinfo(hdr)):
        ws.merge_cells(start_row=4 + k_, start_column=1, end_row=4 + k_, end_column=n)
        c = ws.cell(4 + k_, 1, ln)
        c.font, c.alignment = Font(size=9, color="404040"), Alignment(horizontal="left", vertical="center")
    for ci, t in enumerate(["SL.NO", "SPONSOR NAME", "COMPANY LABOUR SALARY", "", "", "", "OUT LABOUR SALARY", "", "", "", "TOTAL SALARY"], 1):
        ws.cell(6, ci, t or None)
    for ci, t in enumerate(_KHEAD[2:10], 3):
        ws.cell(7, ci, t)
    for a, b in ((1, 1), (2, 2), (11, 11)):
        ws.merge_cells(start_row=6, start_column=a, end_row=7, end_column=b)
    ws.merge_cells(start_row=6, start_column=3, end_row=6, end_column=6)
    ws.merge_cells(start_row=6, start_column=7, end_row=6, end_column=10)
    for r in (6, 7):
        for ci in range(1, n + 1):
            c = ws.cell(r, ci)
            c.fill, c.font, c.alignment = fill, Font(bold=True, size=13 if r == 6 and 3 <= ci <= 10 else 11), Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[7].height = 30
    first = 8
    for ri, row in enumerate(d.itertuples(index=False), first):
        for ci, (c_, v) in enumerate(zip(_KCOLS, row), 1):
            if c_ in ("Out Person", "Com. Person"):
                v = int(v) if v == v else 0
            elif c_ not in ("S/L", "Sponsor Name"):
                v = float(v) if v == v else 0.0
            c = ws.cell(ri, ci, v)
            if isinstance(v, float):
                c.number_format = '#,##0.00_-;-#,##0.00_-;0_-'
            c.alignment = Alignment(horizontal="center" if c_ in ("S/L", "Com. Person", "Out Person") else "left" if c_ == "Sponsor Name" else "right", vertical="center")
    last = first + len(d) - 1
    for ci in range(1, n + 1):
        c = ws.cell(last, ci)
        c.fill, c.font = fill, Font(bold=True)
    ws.cell(last, 2).alignment = Alignment(horizontal="center")
    for ri in range(6, last + 1):
        ws.row_dimensions[ri].height = ws.row_dimensions[ri].height or (20 if ri >= first else None)
        for ci in range(1, n + 1):
            ws.cell(ri, ci).border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for a, b in _KGRP:
        for ri in range(6, last + 1):
            for ci in range(a + 1, b + 2):
                c = ws.cell(ri, ci)
                bd = c.border
                c.border = Border(left=blk if ci == a + 1 else bd.left, right=blk if ci == b + 1 else bd.right,
                                  top=blk if ri == 6 else bd.top, bottom=blk if ri == last else bd.bottom)
    for ci, w in enumerate([7, 38, 11, 13, 13, 15, 11, 13, 13, 15, 16], 1):
        ws.column_dimensions[L(ci)].width = w
    ws.freeze_panes = ws.cell(first, 3)
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    fr = last + 2
    ws.cell(fr, 1, "Prepared by").font = Font(size=9)
    ws.cell(fr + 1, 1, str(S("prepared_by") or "")).font = Font(bold=True)
    ws.cell(fr, max(n - 2, 3), "Approved by").font = Font(size=9)
    c = ws.cell(fr + 3, 1, f"Printed {dmy(today())}  |  {len(d) - 1} rows")
    c.font = Font(size=8, color="555555")
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def kofil_show(d, hdr, uid=""):
    _kofil_html(d, hdr)
    nm = "Kofil_wise"
    c = st.columns([1, 1.3, 1.3, 6])
    c[0].download_button("⬇ CSV", _csv_bytes(d), f"{nm}_{today()}.csv", "text/csv", key="csv_k" + uid,
                         on_click=_act, args=("Download CSV", f"{nm} | {hdr}", nm))
    try:
        c[1].download_button("⬇ PDF (print)", kofil_pdf(d, hdr), f"{nm}_{today()}.pdf", "application/pdf", key="pdf_k" + uid,
                             on_click=_act, args=("Print / PDF", f"{nm} | {hdr}", nm))
        c[2].download_button("⬇ Excel", kofil_xlsx(d, hdr), f"{nm}_{today()}.xlsx",
                             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="xl_k" + uid,
                             on_click=_act, args=("Download Excel", f"{nm} | {hdr}", nm))
    except ImportError:
        c[1].caption("pip install reportlab openpyxl")


PCOLS = ["Code", "Name", "Join Date", "Iqama ID", "Passport No", "Company", "Section", "Sponsor", "Labour", "Pay", "Mode",
         "Monthly Basic Rate", "Hr Rate", "OT Rate", "Days", "Leave", "Return", "Absent", "No Work", "Normal Hrs", "OT Hrs", "Wknd Hrs",
         "Hol Hrs", "Total Hrs", "Basic", "Food", "Special Allow", "Other Allow", "OT Pay", "Wknd OT", "Hol Pay", "Ex Days",
         "Ex.hrs Pay", "Allowances", "Bonus", "Advance", "Absent Ded", "Deduction", "Net", "Bank", "Cash", "Invoice", "W.Place"]
PVIEW = [c for c in PCOLS if c not in ("Invoice", "W.Place", "Allowances")]
SUMC = ["Days", "Leave", "Return", "Absent", "No Work", "Normal Hrs", "OT Hrs", "Wknd Hrs", "Hol Hrs", "Total Hrs", "Basic", "Food",
        "Special Allow", "Other Allow", "OT Pay", "Wknd OT", "Hol Pay", "Ex Days", "Ex.hrs Pay", "Allowances", "Bonus",
        "Advance", "Absent Ded", "Deduction", "Net", "Bank", "Cash", "Invoice"]


def _wd(y, m, we):
    n = calendar.monthrange(y, m)[1]
    return n - sum(date(y, m, k).weekday() == we for k in range(1, n + 1))


def view_pay(p):
    d = p[PVIEW].copy()
    for c in ("Monthly Basic Rate", "Hr Rate"):
        d[c] = d[c].where(d[c] != 0, "")
    d = sign(d)
    d = d.rename(columns={"Monthly Basic Rate": "Monthly Basic", "Special Allow": "Sp. Allow", "Absent Ded": "Ab. Ded",
                          "Signature": "Employee Signature", "Finger": "Emp. Finger", "Net": "Net Amt."})
    d["W.Place"] = p["W.Place"].values if "W.Place" in p.columns else ""   # always shown; filled only for workers who worked at 2 / 3 places
    return d


def _isna(v):
    return v is None or (isinstance(v, float) and v != v)


def _id(v):
    return None if _isna(v) else int(v)


_NOCARD = []          # (code, name, company) of workers who worked at a 'needs rate card' company without a card (filled by calc_payroll)


def calc_payroll(d1, d2, sec=(), lt=(), pt=(), spn=(), co=(), qs="", cyc=False, merge=True, wmap=None):
    """Monthly staff (per month, or per pay period when cyc):
      working days = days - Fridays - special holidays (for that company / kofil / section)
      Basic = sum of (basic in force that day / working days) over present + leave working days. The basic in force grows
        by the service increment (Settings: +amount after every N years from the joining date).
      Food, Other allowance = amount / working days x (present + leave + NO-WORK days); Special allowance is FIXED
      Absent working day (A, or not marked): basic / total days of the month is cut from basic AND the same amount is deducted again as a penalty
      No-work day (O): that day's basic is not paid, but NO penalty and NO food / allowance deduction
      Full month present: Bonus = basic / total days of the month.
      Extra-hour pay (per company): a day with more than N hours pays one hour of basic = basic / (N x days of the month)
      Work on Friday = OT rate; work on a special holiday = holiday rate (0 = OT rate), all hours.
    Hourly staff: normal hours x rate, OT / Friday hours x OT rate (own, else normal rate), holiday hours x holiday rate.
    Plain Python loops (no per-employee pandas work): thousands of employees take seconds."""
    e = apply_f(emp_df(None), (), lt, pt, (), (), qs)   # deactivated staff stay in old periods
    att = q("SELECT emp_id, day, status, hours, ot_hours, company_id, dept_id, sponsor_id FROM attendance WHERE day BETWEEN ? AND ?", (d1, d2))
    adj = q("SELECT emp_id, kind, amount, day FROM adjustments WHERE day BETWEEN ? AND ?", (d1, d2))
    hva = q("SELECT company_id, dept_id, amount, mode FROM heavy_allow")
    heavy = {(None if _isna(c_) else int(c_), None if _isna(d_) else int(d_)): (m_ if isinstance(m_, str) else "Amount", 0.0 if _isna(a_) else float(a_))
             for c_, d_, a_, m_ in zip(hva.company_id, hva.dept_id, hva.amount, hva["mode"])}
    cfl = q("SELECT id, ot_paid, food_paid, bonus_paid, need_card FROM companies")            # per company: OT / Food / Bonus paid?, needs a rate card?
    co_cfg = {int(i): tuple(v_ if isinstance(v_, str) else d_ for v_, d_ in ((a_, "Yes"), (b_, "Yes"), (c_, "Yes"), (d2_, "No")))
              for i, a_, b_, c_, d2_ in zip(cfl.id, cfl.ot_paid, cfl.food_paid, cfl.bonus_paid, cfl.need_card)}
    rc = q("SELECT emp_id, company_id, basic, food, ot_rate, special, bonus, from_day FROM emp_rates")  # rate card: this worker's own rates at one company
    rh = q("SELECT emp_id, company_id, from_day, until_day, basic, food, ot_rate, special, bonus FROM emp_rate_hist")   # earlier versions of a card
    n_ = lambda v_: None if _isna(v_) else float(v_)
    s_ = lambda v_: "" if _isna(v_) or v_ is None else str(v_)
    tup_ = lambda b_, f_, o_, p_, g_: (n_(b_), n_(f_), n_(o_), n_(p_), g_ if g_ in ("Yes", "No") else None)
    cvers = {}      # (worker, company) -> [(valid from, valid until, card)]: a card can change when the worker comes back
    for a_, b_, fd_, ud_, c_, d_, e_, f_, g_ in zip(rh.emp_id, rh.company_id, rh.from_day, rh.until_day, rh.basic, rh.food, rh.ot_rate, rh.special, rh.bonus):
        cvers.setdefault((int(a_), int(b_)), []).append((s_(fd_), s_(ud_) or "9999-12-31", tup_(c_, d_, e_, f_, g_)))
    for a_, b_, c_, d_, e_, f_, g_, fd_ in zip(rc.emp_id, rc.company_id, rc.basic, rc.food, rc.ot_rate, rc.special, rc.bonus, rc.from_day):
        cvers.setdefault((int(a_), int(b_)), []).append((s_(fd_), "9999-12-31", tup_(c_, d_, e_, f_, g_)))

    def card_ix(emp, cid_, day):   # index of the card version valid on that day (-1 = no card)
        for i_, (f_, u_, _t) in enumerate(cvers.get((emp, cid_), []) if cid_ is not None else []):
            if f_ <= day < u_:
                return i_
        return -1
    _NOCARD.clear()
    trf = q("SELECT emp_id, day, from_company, from_dept, from_sponsor FROM transfers ORDER BY day")   # place history: a day before a transfer belongs to the OLD place
    tr_by = {}
    for t_ in trf.itertuples(index=False):
        tr_by.setdefault(int(t_.emp_id), []).append((str(t_.day), _id(t_.from_company), _id(t_.from_dept), _id(t_.from_sponsor)))
    bkp = q("SELECT emp_id, SUM(amount) AS a FROM bank_pay WHERE period_from BETWEEN ? AND ? GROUP BY emp_id", (d1, d2))   # this month's Bank part ('Both' workers)
    bank_m = {int(i): float(a_) for i, a_ in zip(bkp.emp_id, bkp.a)}
    hol = [(h.from_day, h.to_day, _id(h.company_id), _id(h.dept_id), _id(h.sponsor_id), h.rate)
           for h in q("SELECT * FROM holidays").itertuples()]
    cn, sn, kn = (dict(q(f"SELECT id,name FROM {t}").values) for t in ("companies", "departments", "sponsors"))
    exc = q("SELECT id, exh_mode, exh_hours FROM companies")
    ex_cfg = {int(i): (m_ if isinstance(m_, str) else "Off", 10.0 if _isna(h_) else float(h_))
              for i, m_, h_ in zip(exc.id, exc.exh_mode, exc.exh_hours)}
    exr = q("SELECT company_id, dept_id, mode, hours FROM exh_rules")        # Extra-hour rule of a Company + Section (Company labour only)
    ex_sec = {(int(c_), int(d_)): (m_, 10.0 if _isna(h_) else float(h_)) for c_, d_, m_, h_ in zip(exr.company_id, exr.dept_id, exr["mode"], exr.hours)
              if not _isna(c_) and not _isna(d_)}
    nm = lambda d, k: "-" if k is None else d.get(int(k), "-")
    std, otm, we = float(S("std_hours")), float(S("ot_mult")), int(S("weekend"))
    gp, gn = float(S("gosi_pct")), S("gosi_nat").strip().lower()
    inc_y, inc_a, inc_rep = int(float(S("inc_years"))), float(S("inc_amount")), S("inc_repeat") == "Yes"
    inc_since = _inc_since()
    D1, D2 = date.fromisoformat(d1), date.fromisoformat(d2)
    by_emp, adj_by = {}, {}
    for t in att.itertuples(index=False):
        by_emp.setdefault(int(t.emp_id), []).append(t)
    home = dict(zip(e.id, e.company_id)) if wmap else {}
    wend = {w_[0]: w_[1] for w_ in wmap.values()} if wmap else {}
    for t in adj.itertuples(index=False):
        if wmap:   # All-companies sheet: an adjustment belongs to the pay period of the worker's own (current) company
            w_ = wmap.get(_id(home.get(int(t.emp_id))), wmap.get(None))
            if w_ is None or not (w_[0] <= t.day <= w_[1]):
                continue
        adj_by.setdefault(int(t.emp_id), []).append((t.kind, 0.0 if _isna(t.amount) else float(t.amount)))
    hm, wkc = {}, {}

    def hrate(day, cid, sid, kid):   # None = not a special holiday for this place, else rate/hour (0 = OT rate)
        k = (day, cid, sid, kid)
        if k not in hm:
            hm[k] = None
            for f_, t_, hc, hd, hs, rt_ in hol:
                if f_ <= day <= t_ and (hc is None or hc == cid) and (hd is None or hd == sid) and (hs is None or hs == kid):
                    hm[k] = float(rt_ or 0)
                    break
        return hm[k]

    def is_wk(ds):
        if ds not in wkc:
            wkc[ds] = date.fromisoformat(ds).weekday() == we
        return wkc[ds]

    rows = []
    for r in e.itertuples(index=False):
        rws = by_emp.get(int(r.id))
        if not rws:
            continue
        cur = (_id(r.company_id), _id(r.dept_id), _id(r.sponsor_id))
        R, place, rtm = [], {}, {}
        for t in rws:   # (day, status, hours, ot, cid, sid, kid, weekend?, holiday rate or None, month key)
            old_ = next(((a_, b_, c_) for d_, a_, b_, c_ in tr_by.get(int(r.id), []) if t.day < d_), cur)   # no place saved on the row: the place he had on that day
            cid = _id(t.company_id) if _id(t.company_id) is not None else old_[0]
            sid = _id(t.dept_id) if _id(t.dept_id) is not None else old_[1]
            kid = _id(t.sponsor_id) if _id(t.sponsor_id) is not None else old_[2]
            if wmap:   # every day is paid in the pay period of the company where it was worked
                w_ = wmap.get(cid, wmap.get(None))
                if w_ is None or not (w_[0] <= t.day <= w_[1]):
                    continue
            place[t.day] = (cid, sid, kid)
            R.append((t.day, t.status, 0.0 if _isna(t.hours) else float(t.hours), 0.0 if _isna(t.ot_hours) else float(t.ot_hours),
                      cid, sid, kid, is_wk(t.day), hrate(t.day, cid, sid, kid), ("P" + w_[0] if wmap else "P") if cyc else t.day[:7], card_ix(int(r.id), cid, t.day)))
        if not R:
            continue
        nwf = lambda x: x[7] or x[8] is not None   # weekend or special holiday
        nonwork = lambda d: is_wk(d.isoformat()) or hrate(d.isoformat(), *place.get(d.isoformat(), cur)) is not None

        def rt(ds, base):   # monthly basic in force on that day (the basic of the place + the service increment counted from the joining date)
            k_ = (ds, base)
            if k_ not in rtm:
                rtm[k_] = base + inc_a * rate_steps(r.join_date, date.fromisoformat(ds), inc_y, inc_rep, inc_since)
            return rtm[k_]

        bm = {}

        def bounds(mth):   # first day, last day, days, working days of the month (or of the whole pay period)
            if mth not in bm:
                if cyc and wmap and len(mth) > 1:
                    lo = date.fromisoformat(mth[1:])
                    nd = (date.fromisoformat(wend[mth[1:]]) - lo).days + 1
                elif cyc:
                    lo, nd = D1, (D2 - D1).days + 1
                else:
                    y_, m_ = int(mth[:4]), int(mth[5:])
                    lo, nd = date(y_, m_, 1), calendar.monthrange(y_, m_)[1]
                bm[mth] = (lo, lo + timedelta(nd - 1), nd, max(sum(not nonwork(lo + timedelta(k)) for k in range(nd)), 1))
            return bm[mth]

        ad = adj_by.get(int(r.id), [])
        monthly = r.pay_type == "Monthly"
        full, gap, gap_used, pall, spa_used, mlast = set(), {}, set(), {}, set(), {}
        rest_used = set()
        marked_any = {t.day for t in rws}
        if monthly:
            for mth in sorted({x[9] for x in R}):
                lo, hi, nd, wd0 = bounds(mth)
                mr = [x for x in R if x[9] == mth]
                da, db = date.fromisoformat(min(x[0] for x in mr)), date.fromisoformat(max(x[0] for x in mr))
                mlast[mth] = max(x[0] for x in mr)
                span = sum(not nonwork(da + timedelta(k)) for k in range((db - da).days + 1))
                nk = [x for x in mr if not nwf(x)]
                gap[mth] = max(span - sum(1 for x in nk if x[1] in ("Present", "Leave", "Return", "Absent", "Off")), 0)
                if wmap:   # a working day marked anywhere (another company, another pay period) is not a gap
                    gap[mth] = sum(1 for k in range((db - da).days + 1) if not nonwork(da + timedelta(k)) and (da + timedelta(k)).isoformat() not in marked_any)
                pall[mth] = sum(1 for x in nk if x[1] in ("Present", "Leave", "Return"))
                if not wmap and lo >= D1 and hi <= D2 and sum(1 for x in nk if x[1] in ("Present", "Leave")) >= wd0:      # leave days count for the bonus; a Return day does NOT (no bonus that month)
                    full.add(mth)
            if wmap:   # moved between companies: bonus if every working day is Present and the days together cover his own company's period
                w_ = wmap.get(max(R, key=lambda x: x[0])[4], wmap.get(None))   # the LAST workplace's pay period
                nk_ = [x for x in R if not nwf(x)]
                mk_ = {t.day: t.status for t in rws}                 # every day he marked, at any company (also days that fall in another month's sheet)
                wd_ = [date.fromisoformat(w_[0]) + timedelta(k) for k in range((date.fromisoformat(w_[1]) - date.fromisoformat(w_[0])).days + 1)] if w_ else []
                cover_ = bool(wd_) and all(mk_.get(dd.isoformat()) in ("Present", "Leave") for dd in wd_ if not nonwork(dd))   # the whole pay period of his last place worked (P/L), part of it at another place / in another month
                if w_ and nk_ and all(x[1] in ("Present", "Leave") for x in nk_) and not any(gap.values()) and (cover_ or
                        (date.fromisoformat(max(x[0] for x in R)) - date.fromisoformat(min(x[0] for x in R))).days + 1 >= (date.fromisoformat(w_[1]) - date.fromisoformat(w_[0])).days + 1):
                    full = {x[9] for x in R}
        groups = {}
        for x in R:
            groups.setdefault((x[4], x[5], x[6], x[10]), []).append(x)
        first, otr_show, erows = True, 0.0, []
        for (cid, sid, kid, cvk) in sorted(groups, key=lambda k: tuple((v is None, v or 0) for v in k)):
            g = groups[(cid, sid, kid, cvk)]
            card = cvers[(int(r.id), cid)][cvk][2] if cvk >= 0 else None
            c_ot, c_fd, c_bn, c_nd = co_cfg.get(cid, ("Yes", "Yes", "Yes", "No")) if cid is not None else ("Yes", "Yes", "Yes", "No")
            if card is None and c_nd == "Yes":
                _NOCARD.append((r.code, r.name, nm(cn, cid)))                  # worked here but has no rate card: his own rates are used
            base_r = card[0] if card and card[0] is not None else r.rate        # basic of this place
            fd_r = card[1] if card and card[1] is not None else (0.0 if c_fd == "No" else r.food_allow)
            otx_ = card[2] if card and card[2] is not None and card[2] > 0 else None
            ot_on = otx_ is not None or (c_ot != "No" and bool(r.ot_rate) and r.ot_rate > 0)                            # OT paid here? (company No, unless his card has an OT rate)
            ot_base = otx_ if otx_ is not None else r.ot_rate
            sp_r = card[3] if card and card[3] is not None else r.special_allow
            pres = [x for x in g if x[1] == "Present"]
            nor, wkd, hold = [x for x in pres if not nwf(x)], [x for x in pres if x[7] and x[8] is None], [x for x in pres if x[8] is not None]
            ot_h, reg_h = sum(x[3] for x in nor), sum(x[2] for x in nor)
            wk_h, hol_h = sum(x[2] + x[3] for x in wkd), sum(x[2] + x[3] for x in hold)
            basic = food = spa = oth = bonus = ot_pay = wk_pay = hol_pay = abs_ded = ex_pay = 0.0
            days_ab, days_nw, ex_days = sum(1 for x in g if x[1] == "Absent"), sum(1 for x in g if x[1] == "Off"), 0
            if monthly:
                days_ab = days_nw = 0
                ex_mode, ex_thr = ex_cfg.get(cid, ("Off", 10.0))
                if r.labour_type == "Company" and cid is not None and sid is not None and (int(cid), int(sid)) in ex_sec:
                    ex_mode, ex_thr = ex_sec[(int(cid), int(sid))]       # the section rule replaces the company setting for this section
                for mth in sorted({x[9] for x in g}):
                    gm = [x for x in g if x[9] == mth]
                    lo, hi, nd, wdm = bounds(mth)
                    rate_m = rt(mlast[mth], base_r)
                    otr = otr_show = ot_base if ot_base > 0 else rate_m / wdm / std * otm
                    p_ = [x for x in gm if x[1] == "Present" and not nwf(x)]
                    l_ = [x for x in gm if x[1] in ("Leave", "Return") and not nwf(x)]
                    w_ = [x for x in gm if x[1] == "Present" and x[7] and x[8] is None]
                    h_ = [x for x in gm if x[1] == "Present" and x[8] is not None]
                    paid = len(p_) + len(l_)
                    nwk = sum(1 for x in gm if x[1] == "Off" and not nwf(x))
                    ab = sum(1 for x in gm if x[1] == "Absent" and not nwf(x))
                    if mth not in gap_used:
                        ab += gap.get(mth, 0)
                        gap_used.add(mth)
                    days_ab += ab
                    days_nw += nwk
                    # calendar rule: basic / food = amount / days of the pay period x the calendar days he was at this place
                    # (worked days, leave, Fridays / holidays inside his stay); absent and no-work days are not paid
                    mdays = marked_any if wmap else {x[0] for x in R if x[9] == mth}
                    rows_ = {x[0]: x for x in gm}
                    d0, d9 = date.fromisoformat(min(rows_)), date.fromisoformat(max(rows_))
                    try:
                        jd_ = date.fromisoformat(str(r.join_date)[:10])
                    except ValueError:
                        jd_ = None
                    while d0 > lo and nonwork(d0 - timedelta(1)) and (d0 - timedelta(1)).isoformat() not in mdays and (jd_ is None or jd_ <= d0 - timedelta(1)):
                        d0 -= timedelta(1)                    # rest days just before his first working day of the period
                    if d9 < hi and all(nonwork(d9 + timedelta(k)) and (d9 + timedelta(k)).isoformat() not in mdays for k in range(1, (hi - d9).days + 1)):
                        d9 = hi                                # only rest days left until the period ends
                    paid_d, nw_d = [], 0
                    for k in range((d9 - d0).days + 1):
                        dd = d0 + timedelta(k)
                        ds = dd.isoformat()
                        x = rows_.get(ds)
                        if x is not None:
                            if nwf(x) or x[1] in ("Present", "Leave", "Return"):
                                paid_d.append(ds)
                            elif x[1] == "Off":
                                nw_d += 1
                        elif ds not in mdays and nonwork(dd) and (mth, ds) not in rest_used:
                            paid_d.append(ds)
                            rest_used.add((mth, ds))
                    basic += sum(rt(ds, base_r) for ds in paid_d) / nd
                    food += fd_r / nd * (len(paid_d) + nw_d)
                    if pall.get(mth):
                        spa += sp_r * paid / pall[mth]    # fixed amount, shared by days worked at each place
                    elif mth not in spa_used:
                        spa += sp_r
                        spa_used.add(mth)
                    oth += r.other_allow / nd * (len(paid_d) + nw_d)
                    abs_ded += rate_m / nd * ab
                    if ex_mode != "Off" and ex_thr > 0:
                        exd = sum(1 for x in p_ if x[2] + x[3] > ex_thr)
                        ex_days += exd
                        ex_pay += rate_m / (ex_thr * nd) * exd
                    if ot_on and not (ex_mode == "Instead of OT" and ex_thr > 0):
                        ot_pay += sum(x[3] for x in p_) * otr
                    if ot_on:                                      # OT = No: no OT, and no pay for work on Friday / special holiday either
                        wk_pay += sum(x[2] + x[3] for x in w_) * otr
                        hol_pay += sum((x[2] + x[3]) * (x[8] if x[8] > 0 else otr) for x in h_)
                    if mth in full and r.labour_type == "Company":   # Outside labour gets NO bonus at all
                        hv_m, hv_a = heavy.get((cid, sid), (None, 0.0))   # Section bonus (e.g. 100 for heavy work) replaces the usual bonus
                        bn_ = card[4] if card else None                  # worker's own Yes / No (rate card) beats the section, the section beats the company
                        has_a = hv_m == "Amount" and hv_a > 0
                        pay_ = False if bn_ == "No" else True if bn_ == "Yes" else False if hv_m == "No bonus" else True if has_a else c_bn != "No"
                        if pay_:
                            bonus += (hv_a if has_a else rate_m / nd) * ((len(paid_d) / nd) if wmap else ((len(p_) + sum(1 for x in l_ if x[1] == "Leave")) / wdm))
            else:
                oe = otr_show = ot_base if ot_base > 0 else base_r
                basic, ot_pay, wk_pay = reg_h * base_r, (ot_h * oe if ot_on else 0.0), (wk_h * oe if ot_on else 0.0)
                hol_pay = sum((x[2] + x[3]) * (x[8] if x[8] > 0 else oe) for x in hold) if ot_on else 0.0
            add = sum(a_ for k_, a_ in ad if k_ not in ("Advance", "Deduction", "Other Allowance", "Allowance")) if first else 0
            oth += sum(a_ for k_, a_ in ad if k_ in ("Other Allowance", "Allowance")) if first else 0      # shows in the Other Allow column of the sheet
            adv = sum(a_ for k_, a_ in ad if k_ == "Advance") if first else 0
            ded = sum(a_ for k_, a_ in ad if k_ == "Deduction") if first else 0
            first = False
            ded += basic * gp / 100 if str(r.nationality).strip().lower() == gn else 0
            net = basic + food + spa + oth + bonus + ot_pay + wk_pay + hol_pay + ex_pay + add - adv - abs_ded - ded
            tot_h = reg_h + ot_h + wk_h + hol_h
            ba_ = bank_m.get(int(r.id), 0.0 if _isna(r.bank_amount) else float(r.bank_amount))
            bank_ = net if r.pay_mode == "Bank" else (min(max(ba_, 0.0), max(net, 0.0)) if r.pay_mode == "Both" else 0.0)   # Both: fixed Bank amount, the rest Cash
            erows.append({"Code": r.code, "Name": r.name, "Join Date": r.join_date, "Iqama ID": r.id_no or "",
                          "Passport No": r.passport_no or "", "Company": nm(cn, cid), "Section": nm(sn, sid),
                          "Sponsor": nm(kn, kid), "Labour": r.labour_type, "Pay": r.pay_type, "Mode": r.pay_mode,
                          "Monthly Basic Rate": rt(d2, base_r) if monthly else 0, "Hr Rate": 0 if monthly else base_r,
                          "OT Rate": (otr_show if ot_on else 0.0), "Days": len(pres), "Leave": sum(1 for x in g if x[1] == "Leave"), "Return": sum(1 for x in g if x[1] == "Return"),
                          "Absent": days_ab, "No Work": days_nw, "Normal Hrs": reg_h, "OT Hrs": ot_h, "Wknd Hrs": wk_h,
                          "Hol Hrs": hol_h, "Total Hrs": tot_h, "Basic": basic, "Food": food, "Special Allow": spa,
                          "Other Allow": oth, "OT Pay": ot_pay, "Wknd OT": wk_pay, "Hol Pay": hol_pay, "Ex Days": ex_days,
                          "Ex.hrs Pay": ex_pay, "Allowances": add, "Bonus": bonus, "Advance": adv, "Absent Ded": abs_ded,
                          "Deduction": ded, "Net": net, "Bank": bank_, "Cash": net - bank_, "Invoice": tot_h * r.bill_rate, "W.Place": "Rate?" if (card is None and c_nd == "Yes") else "", "_pl": (cid, sid, kid)})
        if merge and len(erows) > 1:   # transferred inside the period: one line, shown at the LAST workplace
            lastr = max(R, key=lambda x: x[0])
            m0 = dict(erows[0])
            for k_ in SUMC:
                m0[k_] = sum(x[k_] for x in erows)
            m0["Company"], m0["Section"], m0["Sponsor"] = nm(cn, lastr[4]), nm(sn, lastr[5]), nm(kn, lastr[6])
            if r.pay_mode == "Both":                      # one fixed Bank amount for the whole month, the rest Cash
                ba_ = bank_m.get(int(r.id), 0.0 if _isna(r.bank_amount) else float(r.bank_amount))
                m0["Bank"] = min(max(ba_, 0.0), max(m0["Net"], 0.0))
                m0["Cash"] = m0["Net"] - m0["Bank"]
            npl_ = len({x["_pl"] for x in erows})     # places (a card change at the same place is not a second place)
            m0["W.Place"] = ((f"W.Place {npl_}" if npl_ > 1 else "") + (" Rate?" if any(x["W.Place"] for x in erows) else "")).strip()     # worked at 2 / 3 places: one salary line, remark says how many
            erows = [m0]
        elif len(erows) > 1:           # transferred: one salary line per workplace, numbered in the Remarks column
            for i_, er_ in enumerate(erows, 1):
                if len({x["_pl"] for x in erows}) > 1:
                    er_["W.Place"] = f"W.Place {i_}" + (" Rate?" if er_["W.Place"] else "")
        rows.extend(erows)
    df = pd.DataFrame(rows, columns=PCOLS).round(2)
    if len(df):          # Net is a whole amount: 50 fils or more goes UP (583.50 = 584, 583.49 = 583; a minus amount away from zero)
        nt = df["Net"].astype(float)
        up = (nt.abs() + 0.5) // 1
        nr = up.where(nt >= 0, -up)
        bk = df["Bank"].astype(float)
        whole = (bk >= nt.clip(lower=0) - 0.005) & (nt > 0)               # Both: the Bank amount was bigger than Net, so Bank = all of Net
        bk = bk.where(~whole, nr.clip(lower=0))
        bk = bk.where(df["Mode"] != "Bank", nr).where(df["Mode"] != "Cash", 0.0)
        df["Net"], df["Bank"], df["Cash"] = nr, bk, nr - bk
    for col, v in (("Section", sec), ("Company", co), ("Sponsor", spn)):
        if v:
            df = df[df[col].isin(v)]
    return df


init_guard()
cur_ = S("currency")
LOGIN_CSS = """<style>
[data-testid="stHeader"],[data-testid="stSidebar"],[data-testid="collapsedControl"],[data-testid="stSidebarCollapsedControl"]{display:none}
.stApp{background:#f3f6fb}
.block-container{padding:0 !important;max-width:100% !important}
[data-testid="stHorizontalBlock"]{gap:0 !important}
.lg-left{min-height:100vh;box-sizing:border-box;padding:34px 56px;display:flex;flex-direction:column;justify-content:space-between;color:#fff;background:radial-gradient(circle at 88% 6%,rgba(255,255,255,.13) 0,rgba(255,255,255,0) 24%),radial-gradient(circle at 72% 60%,rgba(222,196,96,.30) 0,rgba(222,196,96,0) 16%),radial-gradient(circle at 6% 94%,rgba(70,110,210,.55) 0,rgba(70,110,210,0) 26%),linear-gradient(160deg,#0f2447 0%,#0f4c75 55%,#0e7c86 100%)}
.lg-left,.lg-left *{color:#fff !important}
.lg-brand{display:flex;align-items:center;gap:12px;font-size:17px}
.lg-logo{display:inline-flex;align-items:center;justify-content:center;width:42px;height:42px;border-radius:12px;background:rgba(255,255,255,.15);border:1px solid rgba(255,255,255,.25);font-weight:800;font-size:15px}
.lg-mid h1{font-size:46px;line-height:1.08;font-weight:800;margin:0 0 18px;padding:0;letter-spacing:-.02em}
.lg-mid p{font-size:16px;line-height:1.6;max-width:470px;opacity:.9;margin:0 0 26px}
.lg-mid ul{list-style:none;padding:0;margin:0}
.lg-mid li{display:flex;align-items:center;gap:12px;margin:0 0 14px;font-size:15px}
.lg-mid li i{font-style:normal;width:26px;height:26px;border-radius:8px;background:rgba(255,255,255,.14);display:inline-flex;align-items:center;justify-content:center;font-size:13px}
.lg-foot{font-size:12px;opacity:.75}
[data-testid="stColumn"]:nth-child(2)>[data-testid="stVerticalBlock"],[data-testid="column"]:nth-child(2)>div>[data-testid="stVerticalBlock"]{min-height:100vh;justify-content:center;padding:0 12%}
[data-testid="stForm"]{background:#fff;border:none !important;border-radius:22px;padding:34px 32px 26px;box-shadow:0 20px 50px rgba(30,60,120,.12)}
.lg-head{text-align:center;margin-bottom:10px}
.lg-head h2{margin:12px 0 2px;padding:0;font-size:26px;font-weight:800;color:#0f2447 !important}
.lg-head p{margin:0;color:#64748b !important;font-size:14px}
.lg-head .lg-logo.big{width:58px;height:58px;border-radius:16px;font-size:20px;background:linear-gradient(135deg,#14808f,#2c6db3);color:#fff !important;border:none}
[data-testid="stForm"] label p{font-size:11px !important;font-weight:700 !important;letter-spacing:.05em;text-transform:uppercase;color:#334155 !important}
[data-testid="stTextInputRootElement"]{border-radius:12px;background:#f8fafc;border:1px solid #dbe3ee}
[data-testid="stFormSubmitButton"] button{width:100%;height:48px;border:none;border-radius:12px;font-weight:700;background:linear-gradient(90deg,#14808f,#2c6db3);box-shadow:0 8px 18px rgba(30,110,170,.30)}
[data-testid="stFormSubmitButton"] button p{color:#fff !important}
</style>"""

def _icon_uri():
    """The helmet-shield picture (stored inside this file) as a data: address for the sidebar / login logo."""
    return "data:image/png;base64," + _ICON_B64


_KEEP_HOURS = 12                                          # how long "Keep me signed in" lasts


def _auth_secret():
    """A random server secret (made once, kept in the settings table) that signs the sign-in cookie."""
    r_ = q("SELECT v FROM settings WHERE k='auth_secret'")
    if not len(r_):
        import secrets
        q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO NOTHING", ("auth_secret", secrets.token_hex(32)), fetch=False)
        r_ = q("SELECT v FROM settings WHERE k='auth_secret'")
    return str(r_.v[0])


def _tok_sig(user, exp, pwh):
    return hmac.new(_auth_secret().encode(), f"{user}|{exp}|{pwh}".encode(), hashlib.sha256).hexdigest()


def _tok_make(user):
    """Signed sign-in token: user, expiry and a signature that also depends on the user's password hash (a password change ends it)."""
    r_ = q("SELECT pw FROM users WHERE username=?", (user,))
    exp = int(datetime.now().timestamp()) + _KEEP_HOURS * 3600
    raw = json.dumps([user, exp, _tok_sig(user, exp, str(r_.pw[0]))])
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def _tok_user(tok):
    """(username, role) when the token is genuine, not expired and the user still exists - else None."""
    try:
        u_, exp, sig = json.loads(base64.urlsafe_b64decode(tok + "=" * (-len(tok) % 4)).decode())
        if int(exp) < datetime.now().timestamp():
            return None
        r_ = q("SELECT username, role, pw FROM users WHERE lower(username)=lower(?)", (str(u_),))
        if len(r_) and hmac.compare_digest(sig, _tok_sig(str(u_), int(exp), str(r_.pw[0]))):
            return r_.username[0], r_.role[0]
    except Exception:
        pass
    return None


def _set_cookie(val, secs):
    """Write (or, with secs=0, delete) the sign-in cookie in the browser (tried two ways: straight in the page, and from a tiny frame)."""
    js = ("try{var w=%s;w.document.cookie='hrm_auth=%s; max-age=%d; path=/; SameSite=Lax'"
          "+(w.location.protocol==='https:'?'; Secure':'');}catch(e){}")
    try:
        st.html("<script>" + js % ("window", val, secs) + "</script>", unsafe_allow_javascript=True)
    except Exception:
        pass
    try:
        import streamlit.components.v1 as _cmp
        _cmp.html("<script>" + js % ("window.parent", val, secs) + "</script>", height=0)
    except Exception:
        pass


if "user" not in st.session_state and not st.session_state.get("_no_auto"):        # signed in earlier with "Keep me signed in"
    try:
        _ck = st.context.cookies.get("hrm_auth")
    except Exception:
        _ck = None
    try:
        _qk = st.query_params.get("k")                   # second place the token is kept (the address bar) when the cookie does not survive
    except Exception:
        _qk = None
    _tu = next((r_ for r_ in (_tok_user(t_) for t_ in (_ck, _qk) if t_) if r_), None)
    if _tu:
        st.session_state.user, st.session_state.role = _tu
    elif _qk:
        try:
            del st.query_params["k"]                     # expired / wrong token
        except Exception:
            pass
if "_ck_js" in st.session_state:                                  # one-off: set / delete the cookie after sign-in / sign-out
    _set_cookie(*st.session_state.pop("_ck_js"))

if "user" not in st.session_state:
    st.markdown(LOGIN_CSS, unsafe_allow_html=True)
    nm_ = S("company")
    ini = ("".join(w[0] for w in nm_.split()[:2]) or "HR").upper()
    _u = _icon_uri()
    lg_s = f'<img src="{_u}" style="width:42px;height:42px;object-fit:contain">' if _u else f'<span class="lg-logo">{html.escape(ini)}</span>'
    lg_b = f'<img src="{_u}" style="width:62px;height:62px;object-fit:contain">' if _u else f'<span class="lg-logo big">{html.escape(ini)}</span>'
    left, right = st.columns([1.15, 1], gap="small")
    left.markdown(
        f'<div class="lg-left"><div class="lg-brand">{lg_s}'
        f'<b>{html.escape(nm_)}</b></div><div class="lg-mid"><h1>Your whole workforce,<br>one clear dashboard.</h1>'
        '<p>Attendance, leave, payroll and Iqama / ID dates for every company, section and kofil, '
        'always up to date and always in one place.</p><ul>'
        '<li><i>✓</i>Alerts before any Iqama / ID expires</li>'
        '<li><i>✓</i>Company, section and kofil wise reports</li>'
        '<li><i>✓</i>Custom date range on every page</li>'
        '<li><i>✓</i>Secure sign in with your own access level</li></ul></div>'
        f'<div class="lg-foot">© {html.escape(nm_)}</div></div>', unsafe_allow_html=True)
    with right:
        with st.form("login"):
            st.markdown(f'<div class="lg-head">{lg_b}'
                        '<h2>Welcome back</h2><p>Sign in to continue</p></div>', unsafe_allow_html=True)
            u = st.text_input("Username", placeholder="👤  your username")
            p_ = st.text_input("Password", type="password", placeholder="🔒  your password")
            keep_ = st.checkbox(f"Keep me signed in ({_KEEP_HOURS} hours)", key="keep_in")
            if st.form_submit_button("Sign in", use_container_width=True):
                r_ = q("SELECT * FROM users WHERE lower(username)=lower(?) AND pw=?", (u.strip(), pw(p_)))
                if len(r_):
                    st.session_state.user, st.session_state.role = r_.username[0], r_.role[0]
                    _tk = _tok_make(r_.username[0]) if keep_ else ""
                    st.session_state["_ck_js"] = (_tk, _KEEP_HOURS * 3600 if keep_ else 0)
                    try:
                        if keep_:
                            st.query_params["k"] = _tk
                        elif "k" in st.query_params:
                            del st.query_params["k"]
                    except Exception:
                        pass
                    _audit_raw(r_.username[0], "Login", "", "signed in")
                    st.rerun()
                else:
                    _audit_raw(u.strip() or "?", "Login failed", "", "wrong username or password")
                    st.error("Wrong username or password")
        if q("SELECT COUNT(*) AS n FROM users WHERE username='admin' AND pw=?", (pw("admin123"),)).n[0]:
            st.caption("First login: admin / admin123 - change it in Users after signing in.")
        else:
            st.caption("Forgot your password? Ask your administrator to reset it.")
        with st.expander("Forgot username / password?"):
            try:
                rk = str(st.secrets.get("RECOVERY_KEY", ""))
            except Exception:
                rk = ""
            key_ = st.text_input("Recovery key", type="password", key="rk")
            if not rk:
                st.info('Recovery is not set up yet. In Streamlit: Manage app > Settings > Secrets, add  '
                        'RECOVERY_KEY = "your-long-secret"  and Save.')
            elif key_ and hmac.compare_digest(key_, rk):
                st.dataframe(q("SELECT username, role FROM users ORDER BY username"), hide_index=True)
                nu = st.text_input("Username (existing = reset password, new = create)", key="rku")
                npw = st.text_input("New password", type="password", key="rkp")
                nr = st.selectbox("Role", ["Admin", "HR", "Manager"], key="rkr")
                if st.button("Save login", key="rks") and nu.strip() and npw:
                    q("INSERT INTO users(username,pw,role) VALUES(?,?,?) ON CONFLICT(username) "
                      "DO UPDATE SET pw=excluded.pw, role=excluded.role", (nu.strip(), pw(npw), nr), fetch=False)
                    st.success("Saved. Now sign in with this username and password.")
            elif key_:
                st.error("Wrong recovery key")
    st.stop()
role = st.session_state.role
ALL = ["Dashboard", "Employees", "Transfer", "Setup", "Attendance", "Bulk Attendance", "Leave", "Adjustments", "Costs", "Payroll",
       "Invoices", "Commission", "Reports", "Settings", "Audit Log"]
MENU = {"Admin": ALL + ["Users"], "HR": [m_ for m_ in ALL if m_ != "Audit Log"], "Manager": ["Dashboard", "Attendance", "Bulk Attendance", "Leave", "Reports"]}[role]
def parse_perms(v):
    """'Attendance:VE|Leave:V' -> {'Attendance': 'VE', 'Leave': 'V'}  (V = show, E = edit, D = delete; no flags = role default)."""
    out = {}
    for part_ in str(v or "").split("|"):
        if part_:
            n_, sep_, f_ = part_.partition(":")
            out[n_] = f_ if sep_ else None
    return out


_pm = q("SELECT perms, lock_ok, fin_ok FROM users WHERE username=?", (st.session_state.user,))
st.session_state["_finok"] = bool(len(_pm) and _pm.fin_ok[0] == 1)       # may finalize (freeze) payroll (Settings > User access)
st.session_state["_lockok"] = bool(len(_pm) and _pm.lock_ok[0] == 1)       # may set / remove the lock date (Settings > User access)
_perm = parse_perms(_pm.perms[0]) if len(_pm) else {}
_restricted = st.session_state.user != "admin" and bool(_perm)     # the main 'admin' can never be locked out
if _restricted:          # this user has his own menu list (set by Admin in Settings > User access)
    MENU = [m_ for m_ in ALL if m_ in _perm] or ["Dashboard"]
MENU = [m_ for m_ in MENU if m_ != "Bulk Attendance" or S("bulk_on") == "Yes"]
_u2 = _icon_uri()
if _u2:
    st.sidebar.markdown(f'<div style="display:flex;align-items:center;gap:10px;margin:4px 0 6px"><img src="{_u2}" style="width:46px;height:46px;object-fit:contain">'
                        f'<span style="font-size:1.45rem;font-weight:700;line-height:1.15;color:#fff">{html.escape(S("company"))}</span></div>', unsafe_allow_html=True)
else:
    st.sidebar.title(f"🏢 {S('company')}")
st.sidebar.write(f"👤 {st.session_state.user} ({role})")
st.sidebar.markdown("""<style>
section[data-testid="stSidebar"] .st-key-logout button{width:100%;padding:.75rem 1rem;font-size:1.1rem;font-weight:800;letter-spacing:.5px;color:#fff;
 background:linear-gradient(135deg,#e11d48,#be123c);border:0;border-radius:14px;box-shadow:0 4px 14px rgba(225,29,72,.45);transition:all .15s}
section[data-testid="stSidebar"] .st-key-logout button:hover{transform:translateY(-2px);box-shadow:0 8px 20px rgba(225,29,72,.6);color:#fff;background:linear-gradient(135deg,#f43f5e,#be123c)}
section[data-testid="stSidebar"] .st-key-logout button:active{transform:translateY(0)}
</style>""", unsafe_allow_html=True)
if st.sidebar.button("⏻  Log out", key="logout", use_container_width=True):
    _audit_raw(st.session_state.user, "Logout", "", "signed out")
    st.session_state.clear()
    st.session_state["_no_auto"] = True                          # the browser still sends the old cookie until the page is reloaded
    try:
        st.query_params.clear()
    except Exception:
        pass
    st.session_state["_ck_js"] = ("", 0)
    st.rerun()
ICON = {"Dashboard": "🏠", "Employees": "👥", "Setup": "🏷️", "Attendance": "🗓️", "Leave": "🌴", "Adjustments": "➕",
        "Costs": "🧾", "Payroll": "💵", "Invoices": "📑", "Reports": "📊", "Transfer": "🔁", "Commission": "💰", "Bulk Attendance": "📆", "Settings": "⚙️", "Users": "🔑", "Audit Log": "📜"}
_hist = st.session_state.setdefault("_hist", [])
_hist[:] = [h_ for h_ in _hist if h_ in MENU]


def _go_back():
    h_ = st.session_state.get("_hist", [])
    if h_:
        st.session_state["menu"] = h_.pop()
        st.session_state["_nopush"] = True


st.sidebar.button(f"⬅ Back to {ICON.get(_hist[-1], '')} {_hist[-1]}" if _hist else "⬅ Back", key="back_btn",
                  on_click=_go_back, disabled=not _hist, use_container_width=True)
if st.session_state.get("menu") not in MENU:
    st.session_state.pop("menu", None)
page = st.sidebar.radio("Menu", MENU, format_func=lambda x: f"{ICON.get(x, '')}  {x}", key="menu")
if st.session_state.get("_lastpage") != page:
    _prev = st.session_state.get("_lastpage")
    if _prev and not st.session_state.pop("_nopush", False) and _prev in MENU and (not _hist or _hist[-1] != _prev):
        _hist.append(_prev)
        del _hist[:-30]
    st.session_state["_lastpage"] = page
    _act("Opened menu", page, page)
_ld = S("lock_date")
_can_lock = st.session_state.role == "Admin" or st.session_state.get("_lockok")
with st.sidebar.expander(f"🔒 Lock date: {_ld}" if _ld else "🔓 Lock date: none"):
    if _can_lock:
        st.caption("Records on or before this date become read-only for everyone except the Admin and users with the Lock permission.")
        try:
            _dv = date.fromisoformat(_ld) if _ld else today()
        except ValueError:
            _dv = today()
        nd_ = st.date_input("Lock up to and including", _dv, key="lock_in")
        lc = st.columns(2)
        if lc[0].button("🔒 Lock", key="lock_go", use_container_width=True):
            q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", ("lock_date", str(nd_)), fetch=False)
            st.rerun()
        if lc[1].button("🔓 Unlock", key="lock_off", use_container_width=True):
            q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", ("lock_date", ""), fetch=False)
            st.rerun()
    else:
        st.write(f"Locked up to **{_ld}**. Records on or before this date cannot be added, changed or deleted." if _ld
                 else "No lock date is set.")
        st.caption("Only the Admin, or a user the Admin permits, can lock / unlock.")
_pf = _perm.get(page) if _restricted else None
if _pf is None:                         # no personal setting: the role decides (Admin / HR edit, Admin delete)
    _CAN_E, _CAN_D = role in ("Admin", "HR"), role == "Admin"
    _RO["E"] = _RO["D"] = True          # old behaviour: nothing is blocked
else:                                   # personal setting for this menu
    _CAN_E, _CAN_D = "E" in _pf, "D" in _pf
    _RO["E"], _RO["D"] = _CAN_E, _CAN_D

# ---------------- Dashboard
def _import_employees():
    """Bulk import of employees (Excel / CSV) - shown inside the Employees menu."""
    T = ["Code", "Name", "Nationality", "ID No", "Passport No", "Phone", "Company", "Section", "Sponsor", "Labour Type", "Pay Type",
         "Pay Mode", "Bank Amount", "Rate", "Food Allow", "Special Allow", "Other Allow", "OT Rate", "Bill Rate", "Join Date", "ID Expiry"]
    st.download_button("⬇ Download template", pd.DataFrame(columns=T).to_csv(index=False), "employee_template.csv")
    st.caption("Labour Type: Company / Outside. Pay Type: Monthly / Hourly. Pay Mode: Bank / Cash / Both (Both: Bank Amount = the part paid by bank, the rest is Cash). "
               "Companies, sections and sponsors are created automatically. Same Code = update.")
    _res = st.session_state.pop("empimp_res", None)           # result of the last import (the file box is emptied after importing)
    if _res:
        st.success(f"Imported / updated {_res[0]} employees")
        if _res[1]:
            st.error(f"🚫 {len(_res[1])} row(s) NOT imported - duplicate Code / Iqama ID / Passport no.:")
            tbl(pd.DataFrame(_res[1]), False)
    _iv = st.session_state.get("empimp_v", 0)
    up = st.file_uploader("Upload .xlsx or .csv", type=["xlsx", "csv"], key=f"empimp_up{_iv}")
    if up is not None:
        df = pd.read_csv(up, dtype=str) if up.name.endswith(".csv") else pd.read_excel(up, dtype=str)
        st.dataframe(df.head(20), use_container_width=True)
        if st.button("Import now", key=f"empimp_go{_iv}"):
            txt = lambda v: "" if pd.isna(v) else str(v).strip()
            num = lambda v: 0.0 if pd.isna(pd.to_numeric(v, errors="coerce")) else float(v)
            dt = lambda v: "" if pd.isna(pd.to_datetime(v, errors="coerce")) else str(pd.to_datetime(v).date())

            def idof(tbl, v):
                v = txt(v)
                if not v:
                    return None
                q(f"INSERT INTO {tbl}(name) VALUES(?) ON CONFLICT DO NOTHING", (v,), fetch=False)
                return int(q(f"SELECT id FROM {tbl} WHERE name=?", (v,)).id[0])

            n, rej = 0, []
            seen = {"c": {}, "i": {}, "p": {}}
            for _, r in df.iterrows():
                if not txt(r.get("Code")):
                    continue
                cd_, id_, ps_ = txt(r.get("Code")), txt(r.get("ID No")), txt(r.get("Passport No"))
                why = []
                for key_, val_, lab_ in (("c", cd_, "Code"), ("i", id_, "ID No"), ("p", ps_, "Passport No")):
                    if _nk(val_) and _nk(val_) in seen[key_]:
                        why.append(f"{lab_} '{val_}' is repeated inside the file (also {seen[key_][_nk(val_)]})")
                ex_ = q("SELECT id FROM employees WHERE UPPER(REPLACE(code,' ',''))=?", (_nk(cd_),))
                why += [m_ for m_ in emp_conflicts("", id_, ps_, skip_id=int(ex_.id[0]) if len(ex_) else None)]
                if why:
                    rej.append({"Code": cd_, "Name": txt(r.get("Name")), "Why rejected": "; ".join(why)})
                    continue
                for key_, val_ in (("c", cd_), ("i", id_), ("p", ps_)):
                    if _nk(val_):
                        seen[key_][_nk(val_)] = cd_
                save_emp(dict(code=txt(r.get("Code")), name=txt(r.get("Name")), nationality=txt(r.get("Nationality")),
                              id_no=txt(r.get("ID No")), passport_no=txt(r.get("Passport No")), phone=txt(r.get("Phone")), company_id=idof("companies", r.get("Company")),
                              dept_id=idof("departments", r.get("Section")), sponsor_id=idof("sponsors", r.get("Sponsor")),
                              labour_type=txt(r.get("Labour Type")) or "Company", pay_type=txt(r.get("Pay Type")) or "Monthly",
                              pay_mode=txt(r.get("Pay Mode")) or "Bank", bank_amount=num(r.get("Bank Amount")), rate=num(r.get("Rate")),
                              food_allow=num(r.get("Food Allow")), special_allow=num(r.get("Special Allow")), other_allow=num(r.get("Other Allow")), ot_rate=num(r.get("OT Rate")),
                              bill_rate=num(r.get("Bill Rate")), join_date=dt(r.get("Join Date")) or str(today()),
                              id_expiry=dt(r.get("ID Expiry"))))
                n += 1
            st.session_state["empimp_res"], st.session_state["empimp_v"] = (n, rej), _iv + 1      # new empty file box
            st.rerun()


# ---------------- Backup & Restore (whole database -> one .zip; works for SQLite and PostgreSQL)
_BK_APP = "hrm-backup-v1"


def _bk_tables():
    if PG:
        d = _run("SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY 1", (), True)
    else:
        d = _run("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY 1", (), True)
    return [str(x) for x in d.iloc[:, 0]]


def _bk_json(v):
    if isinstance(v, (bytes, bytearray, memoryview)):
        import base64
        return {"__b64__": base64.b64encode(bytes(v)).decode()}
    if hasattr(v, "isoformat"):
        return v.isoformat()
    try:
        from decimal import Decimal
        if isinstance(v, Decimal):
            return float(v)
    except Exception:
        pass
    return str(v)


def _bk_read(table):
    """(columns, rows) of one table, straight from the database (no filters, no permission checks)."""
    sql = f'SELECT * FROM "{table}"'
    if PG:
        pool = _pool(DBURL)
        conn = pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql)
                cols, rows = [d[0] for d in cur.description], cur.fetchall()
            conn.commit()
        finally:
            pool.putconn(conn)
    else:
        with sqlite3.connect(DB, timeout=30) as c:
            cur = c.execute(sql)
            cols, rows = [d[0] for d in cur.description], cur.fetchall()
    return cols, [list(r) for r in rows]


def make_backup():
    """Bytes of a .zip: manifest.json + one json file per table."""
    import zipfile
    buf, info = io.BytesIO(), {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for t in _bk_tables():
            cols, rows = _bk_read(t)
            info[t] = len(rows)
            z.writestr(f"data/{t}.json", json.dumps({"columns": cols, "rows": rows}, default=_bk_json, ensure_ascii=False, separators=(",", ":")))
        z.writestr("manifest.json", json.dumps({"app": _BK_APP, "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                                "database": "postgresql" if PG else "sqlite", "tables": info}, indent=1))
    return buf.getvalue()


def read_backup(raw):
    """Check an uploaded backup; returns (manifest, {table: (columns, rows)}) or raises ValueError."""
    import zipfile
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
        man = json.loads(z.read("manifest.json"))
    except Exception:
        raise ValueError("This is not a backup file made by this software (manifest.json is missing).")
    if man.get("app") != _BK_APP or not isinstance(man.get("tables"), dict):
        raise ValueError("This is not a backup file made by this software.")
    data = {}
    for t, n in man["tables"].items():
        try:
            d = json.loads(z.read(f"data/{t}.json"))
        except Exception:
            raise ValueError(f"The backup is damaged: table '{t}' is missing.")
        if len(d["rows"]) != n:
            raise ValueError(f"The backup is damaged: table '{t}' has {len(d['rows'])} rows, expected {n}.")
        for r in d["rows"]:
            for i, v in enumerate(r):
                if isinstance(v, dict) and "__b64__" in v:
                    import base64
                    r[i] = base64.b64decode(v["__b64__"])
        data[t] = (d["columns"], d["rows"])
    return man, data


def restore_backup(data):
    """Put every table back exactly as in the backup (all current data is replaced), in ONE transaction: all or nothing."""
    cur_t = _bk_tables()
    now = {}
    for t in cur_t:   # columns that exist now
        if PG:
            c_ = _run("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=?", (t,), True)
        else:
            c_ = _run(f"SELECT name FROM pragma_table_info('{t}')", (), True)
        now[t] = [str(x) for x in c_.iloc[:, 0]]
    todo = {t: v for t, v in data.items() if t in now}
    skipped = [t for t in data if t not in now]
    if PG:
        from psycopg2.extras import execute_batch
        pool = _pool(DBURL)
        conn = pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE " + ",".join(f'"{t}"' for t in cur_t) + " RESTART IDENTITY CASCADE")
                for t, (cols, rows) in todo.items():
                    use = [i for i, c in enumerate(cols) if c in now[t]]
                    if not use or not rows:
                        continue
                    sql = f'INSERT INTO "{t}"(' + ",".join(f'"{cols[i]}"' for i in use) + ") VALUES(" + ",".join(["%s"] * len(use)) + ")"
                    execute_batch(cur, sql, [tuple(r[i] for i in use) for r in rows], page_size=500)
                for t in todo:
                    if "id" in now.get(t, []):
                        cur.execute("SELECT setval(pg_get_serial_sequence(%s,'id'), COALESCE((SELECT MAX(id) FROM \"" + t + "\"),1), (SELECT MAX(id) IS NOT NULL FROM \"" + t + "\"))", (t,))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            pool.putconn(conn)
    else:
        c = sqlite3.connect(DB, timeout=30)
        try:
            c.execute("PRAGMA foreign_keys=OFF")
            c.execute("BEGIN")
            for t in cur_t:
                c.execute(f'DELETE FROM "{t}"')
            for t, (cols, rows) in todo.items():
                use = [i for i, cn in enumerate(cols) if cn in now[t]]
                if not use or not rows:
                    continue
                c.executemany(f'INSERT INTO "{t}"(' + ",".join(f'"{cols[i]}"' for i in use) + ") VALUES(" + ",".join("?" * len(use)) + ")",
                              [tuple(r[i] for i in use) for r in rows])
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()
    _QC.clear()
    try:
        st.cache_data.clear()
    except Exception:
        pass
    return skipped


def _backup_ui():
    st.caption("A backup is ONE .zip file with ALL data (employees, attendance, rates, payroll, settings, users...). Keep it in a safe place "
               "(it also contains the users' password codes). Restore puts everything back exactly as it was on the backup day.")
    last = S("last_backup")
    st.markdown(f"**Last backup taken:** {last or 'never'}")
    c = st.columns([1, 1, 3])
    if c[0].button("💾 Create backup", key="bk_make"):
        with st.spinner("Preparing the backup..."):
            st.session_state["bk_zip"] = make_backup()
            st.session_state["bk_name"] = "hrm_backup_" + datetime.now().strftime("%Y-%m-%d_%H%M") + ".zip"
        q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", ("last_backup", datetime.now().strftime("%Y-%m-%d %H:%M")), fetch=False)
        _audit_raw(_who(), "Backup", "all", "Backup created: " + st.session_state["bk_name"])
    if st.session_state.get("bk_zip"):
        c[1].download_button("⬇ Download backup", st.session_state["bk_zip"], file_name=st.session_state["bk_name"], mime="application/zip", key="bk_dl")
        st.success(f"Backup ready: {st.session_state['bk_name']} ({len(st.session_state['bk_zip']) / 1024:,.0f} KB). Click Download and keep the file safe.")
    st.markdown("##### ♻ Restore (re-install) a backup")
    bv = st.session_state.get("bk_v", 0)
    up = st.file_uploader("Choose a backup .zip file", type=["zip"], key=f"bk_up{bv}")
    if up is not None:
        try:
            man, data = read_backup(up.getvalue())
        except ValueError as ex:
            st.error(str(ex))
            return
        st.info(f"Backup made on **{man.get('created', '?')}** ({man.get('database', '?')}): " +
                ", ".join(f"{t} {n:,}" for t, n in man["tables"].items() if n))
        st.warning("⚠ Restore REPLACES all data that is in the software now with the backup. Anything entered after the backup day is lost. "
                   "A copy of the current data is prepared for you first so you can go back.")
        ok = st.checkbox("I understand - replace everything with this backup", key=f"bk_ok{bv}")
        if st.button("♻ Restore now", key=f"bk_go{bv}", disabled=not ok):
            with st.spinner("Restoring..."):
                st.session_state["bk_before"] = make_backup()
                st.session_state["bk_before_name"] = "hrm_before_restore_" + datetime.now().strftime("%Y-%m-%d_%H%M") + ".zip"
                try:
                    skipped = restore_backup(data)
                except Exception as ex:
                    st.error(f"Restore failed - nothing was changed. ({ex})")
                    return
            _audit_raw(_who(), "Backup", "all", f"Restored from backup made on {man.get('created', '?')}")
            st.session_state["bk_v"] = bv + 1      # empty file box, tick and word cleared
            st.session_state["bk_done"] = f"Restored the backup of {man.get('created', '?')}." + (f" Tables not known to this version were skipped: {', '.join(skipped)}." if skipped else "")
            st.rerun()
    if st.session_state.get("bk_done"):
        st.success(st.session_state["bk_done"] + " Reload the page (Ctrl+F5) once.")
    if st.session_state.get("bk_before"):
        st.download_button("⬇ Download the data as it was BEFORE the restore (to go back)", st.session_state["bk_before"],
                           file_name=st.session_state.get("bk_before_name", "before_restore.zip"), mime="application/zip", key="bk_dl2")



@st.cache_data(ttl=600, show_spinner=False)
def _pay_month_df(yy, mm):
    """The Payroll sheet (All companies) of one pay month: every company by its own pay cycle and month naming, finalized
    (frozen) workers from the saved rows. Only Code / Labour / Net are kept. Cached 10 minutes so the Dashboard opens fast."""
    win = pay_groups(yy, mm, [])
    if len(win) > 1:
        cm = q("SELECT id, name FROM companies")
        nid = dict(zip(cm.name, cm.id))
        wmap = {}
        for x, y, c in win:
            for n in c:
                wmap[None if n == "-" else int(nid[n])] = (x, y)
        out = calc_payroll(min(w[0] for w in win), max(w[1] for w in win), [], [], [], [], [], "", True, True, wmap)
    else:
        out = calc_payroll(win[0][0], win[0][1], [], [], [], [], [], "", True)
    fz = snap_all(f"{yy}-{mm:02d}")
    if fz is not None and len(fz):
        out = pd.concat([p_ for p_ in (out[~out.Code.isin(set(fz["Code"]))], fz) if len(p_)], ignore_index=True)
    return out[["Code", "Labour", "Net"]].copy() if len(out) else pd.DataFrame({"Code": [], "Labour": [], "Net": []})


@st.cache_data(ttl=600, show_spinner=False)
def _net_month(yy, mm):
    d = _pay_month_df(yy, mm)
    return float(pd.to_numeric(d.Net, errors="coerce").sum()) if len(d) else 0.0


@st.cache_data(ttl=300, show_spinner=False)
def _dash_period(mode, yy, mm, d1, d2):
    """Dashboard numbers of the chosen month (each company by its own pay cycle) or custom dates:
    workers in that Payroll sheet (Company / Outside), Net, and attendance DAYS (Present / Absent / Leave+Return)."""
    wm = None
    if mode == "month":
        pdf = _pay_month_df(yy, mm)
        win = pay_groups(yy, mm, [])
        lo, hi = min(w[0] for w in win), max(w[1] for w in win)
        cm = q("SELECT id, name FROM companies")
        nid = dict(zip(cm.name, cm.id))
        wm = {}
        for x, y, c in win:
            for n_ in c:
                wm[None if n_ == "-" else int(nid[n_])] = (x, y)
    else:
        pdf = calc_payroll(d1, d2, [], [], [], [])
        lo, hi = d1, d2
    ps = pdf.drop_duplicates("Code") if len(pdf) else pdf
    at = q("SELECT status, day, company_id FROM attendance WHERE day BETWEEN ? AND ?", (lo, hi))
    cnt = {"Present": 0, "Absent": 0, "Leave": 0}
    for st_, dy_, ci_ in zip(at.status, at.day, at.company_id):
        if wm is not None:
            c_ = _id(ci_)
            w_ = wm.get(c_) if c_ in wm else wm.get(None)
            if w_ is not None and not (w_[0] <= dy_ <= w_[1]):
                continue
        if st_ in ("Present", "Absent"):
            cnt[st_] += 1
        elif st_ in ("Leave", "Return"):
            cnt["Leave"] += 1
    return {"n": len(ps), "co": int((ps.Labour == "Company").sum()) if len(ps) else 0, "out": int((ps.Labour == "Outside").sum()) if len(ps) else 0,
            "net": float(pd.to_numeric(pdf.Net, errors="coerce").sum()) if len(pdf) else 0.0, "pr": cnt["Present"], "ab": cnt["Absent"], "lv": cnt["Leave"],
            "lo": str(lo), "hi": str(hi)}


if page == "Dashboard":
    if S("marquee_on") == "Yes" and str(S("marquee_text")).strip():
      st.markdown(
        '<style>.mq{position:fixed;top:6px;left:0;right:170px;height:42px;overflow:hidden;white-space:nowrap;'
        'z-index:999990;pointer-events:none}'
        'body:has([data-testid="stSidebar"][aria-expanded="true"]) .mq{left:215px}'
        '.stApp:has([data-testid="stSidebar"][aria-expanded="true"]) .mq{left:215px}'
        '.mq span{display:inline-block;padding-left:100%;font-size:24px;line-height:42px;font-weight:800;color:#ff2e93;'
        'animation:mqmove 18s linear infinite}'
        '@keyframes mqmove{0%{transform:translateX(0)}100%{transform:translateX(-100%)}}</style>'
        f'<div class="mq"><span>{html.escape(str(S("marquee_text")))}</span></div>', unsafe_allow_html=True)
    with st.container(key="dashh"):          # title pulled up into the top margin
        st.header("Dashboard")
    with st.container(key="dashf"):          # compact tomato filter boxes, pulled up into the top margin
        cc_ = st.columns([0.8, 0.8, 0.8, 0.8, 0.8, 2.2])
        for c_ in cc_[:5]:
            c_.markdown('<span class="cb cb-tm"></span>', unsafe_allow_html=True)
        dmo = cc_[0].selectbox("Show", ["Today (all employees)"] + MONTHS, index=0, key="dash_mo")
        dyr = cc_[1].selectbox("Year", year_opts("dash_yr"), index=0, key="dash_yr")
        dcu = cc_[2].checkbox("Use custom dates", key="dash_cu")
        dd1 = dd2 = None
        if dcu:
            dd1 = cc_[3].date_input("From", today().replace(day=1), key="dash_a")
            dd2 = cc_[4].date_input("To", today(), key="dash_b")
    show_dups()
    e = emp_df()
    t = str(today())
    m1 = today().replace(day=1)
    me = (m1.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    a = q("""SELECT a.status, COALESCE(a.hours,0) AS hours, COALESCE(a.ot_hours,0) AS ot_hours, e.name FROM attendance a JOIN employees e ON e.id=a.emp_id
        WHERE a.day=? AND e.active=1 ORDER BY a.id DESC""", (t,))
    n = len(e)
    pr, ab, lv = (int((a.status == x).sum()) for x in ("Present", "Absent", "Leave"))
    lv += int((a.status == "Return").sum())
    nm = max(n - pr - ab - lv, 0)
    n_co = int((e.labour_type == "Company").sum())
    n_out = int((e.labour_type == "Outside").sum())
    dmode = "custom" if dcu else ("month" if dmo != "Today (all employees)" else "today")
    info_ = None
    if dmode != "today":
        info_ = _dash_period(dmode, int(dyr), MONTHS.index(dmo) + 1 if dmode == "month" else 0, str(dd1), str(dd2))
        n, n_co, n_out, pr, ab, lv, nm = info_["n"], info_["co"], info_["out"], info_["pr"], info_["ab"], info_["lv"], 0
        plab = f"{dmo}-{int(dyr)}" if dmode == "month" else f"{dd1} to {dd2}"
        st.caption(f"Showing **{plab}**: workers in that Payroll sheet (each company by its own pay cycle), and attendance in DAYS. Today's view: choose 'Today (all employees)'." if dmode == "month"
                   else f"Showing **{plab}**: workers in the Payroll sheet of these dates, and attendance in DAYS.")

    def donut(parts, center, label):
        tot = sum(v for _, v, _ in parts)
        acc, stops = 0, []
        for _, v, col in parts:
            if v:
                stops.append(f"{col} {acc / tot * 100:.1f}% {(acc + v) / tot * 100:.1f}%")
                acc += v
        bg = ",".join(stops) or "#dfe8e1 0% 100%"
        leg = "".join(f'<div><span class="dot" style="background:{col}"></span>{nme}'
                      f'<b style="float:right">{v}</b></div>' for nme, v, col in parts)
        return (f'<div class="row"><div class="donut" style="background:conic-gradient({bg})"><div>'
                f'<b>{center}</b>{label}</div></div><div class="leg">{leg}</div></div>')

    dday = " (days)" if info_ else ""
    kp = [("👥", "Total Employees", n, "#e3f4e8"), ("🧍", "Present" + (dday or " Today"), pr, "#e3f4e8"),
          ("🌴", "On Leave" + dday, lv, "#fdf1d6"), ("🚫", "Absent" + dday, ab, "#fbe3df")]
    for col_, (ic, lb, v, bg) in zip(st.columns(4), kp):
        sub = (f'<div class="lb" style="margin-top:2px;white-space:nowrap">Company: <b>{n_co}</b> &nbsp;|&nbsp; Outside: <b>{n_out}</b></div>'
               if lb == "Total Employees" else "")
        col_.markdown(f'<div class="card kpi"><div class="ic" style="background:{bg}">{ic}</div>'
                      f'<div><div class="lb">{lb}</div><div class="v">{v}</div>{sub}</div></div>',
                      unsafe_allow_html=True)
    st.write("")
    c1, c2 = st.columns(2)
    c1.markdown('<div class="card"><div class="ttl">Attendance Overview</div>' + donut(
        [("Present", pr, "#2e7d4f"), ("Absent", ab, "#d64933"), ("On Leave", lv, "#f0b429")] +
        ([] if info_ else [("Not marked", nm, "#cfd8d2")]), pr, "Present") + "</div>", unsafe_allow_html=True)
    lvs = q("SELECT status FROM leaves WHERE start<=? AND \"end\">=?", ((info_["hi"], info_["lo"]) if info_ else (str(me), str(m1)))).status
    L = lambda x: int((lvs == x).sum())
    c2.markdown(f'<div class="card"><div class="ttl">Leave Overview ({"selected period" if info_ else "this month"})</div>' + donut(
        [("Approved", L("Approved"), "#2e7d4f"), ("Pending", L("Pending"), "#f0b429"),
         ("Rejected", L("Rejected"), "#d64933")], len(lvs), "Total") + "</div>", unsafe_allow_html=True)
    st.write("")
    vals = []
    for i in range(11, -1, -1):
        mm, yy = today().month - i, today().year
        while mm <= 0:
            mm, yy = mm + 12, yy - 1
        vals.append((date(yy, mm, 1).strftime("%b %y"), _net_month(yy, mm)))
    mx = max(v for _, v in vals) or 1
    bars = "".join(f'<div><small style="font-size:10px;font-weight:700;color:#ff2e93;white-space:nowrap">{v:,.0f}</small><span style="height:{v / mx * 70:.0f}%"></span>{l}</div>'
                   for l, v in vals)
    big = info_["net"] if info_ else vals[-1][1]
    blab = (f"Net payroll {plab}" if info_ else "Net payroll this month") + " (by company pay cycle)" * (dmode != "custom")
    st.markdown(f'<div class="card"><div class="ttl">Monthly Payroll Summary (last 12 months)</div>'
                f'<small>{blab}</small>'
                f'<div style="font-size:26px;font-weight:700">{big:,.0f} {cur_}</div>'
                f'<div class="bars">{bars}</div></div>', unsafe_allow_html=True)
    st.write("")
    if len(e):
        e["days_left"] = (pd.to_datetime(e.id_expiry, errors="coerce") - pd.Timestamp(today())).dt.days
        ex = e[e.days_left <= 60][["code", "name", "section", "sponsor", "id_expiry", "days_left"]]
        if len(ex):
            st.subheader("⚠ ID / Iqama expired or expiring within 60 days")
            tbl(ex.sort_values("days_left"), False)

# ---------------- Employees
elif page == "Employees":
    st.header("Employees / Labour")
    show_dups()
    if st.session_state.get("flash_emp"):
        st.success(st.session_state.pop("flash_emp"))
    cm, ds, sp = q("SELECT * FROM companies"), q("SELECT * FROM departments"), q("SELECT * FROM sponsors")
    pick = lambda t, n: None if n in ("-", "Select") else int(t[t.name == n].id.iloc[0])
    v = st.session_state.get("empv", 0)
    with st.expander("➕ Add employee  (Code, Iqama ID and Passport no. must be unique)"):
        c = st.columns(4)
        code, name = c[0].text_input("Code", key=f"e1{v}"), c[1].text_input("Name", key=f"e2{v}")
        nat, idn = c[2].text_input("Nationality", key=f"e3{v}"), c[3].text_input("ID / Iqama no.", key=f"e4{v}")
        c = st.columns(4)
        pas = c[0].text_input("Passport no.", key=f"e5{v}")
        co = c[1].selectbox("Client company", ["Select"] + cm.name.tolist(), key=f"e6{v}")
        sec = c[2].selectbox("Section", ["Select"] + ds.name.tolist(), key=f"e7{v}")
        spn = c[3].selectbox("Sponsor / Kofil", ["Select"] + sp.name.tolist(), key=f"e8{v}")
        c = st.columns(4)
        lt = c[0].selectbox("Labour type", ["Company", "Outside"], key=f"e9{v}")
        pt = c[1].selectbox("Pay type", ["Monthly", "Hourly"], key=f"e10{v}")
        pm = c[2].selectbox("Pay mode", ["Bank", "Cash", "Both"], key=f"e11{v}")
        rate = c[3].number_input("Normal hour rate (per hour)" if pt == "Hourly" else "Monthly basic salary", 0.0,
                                 key=f"e12{v}{pt}")
        bam = st.number_input("Bank amount per month (only when Pay mode = Both: this much goes to the Bank, the rest is paid in Cash)", 0.0,
                              key=f"e21{v}", disabled=pm != "Both")
        hr_, sfx = pt == "Hourly", (" (monthly staff only)" if pt == "Hourly" else "")
        c = st.columns(4)
        food = c[0].number_input("Food allowance / month" + sfx, 0.0, key=f"e13{v}", disabled=hr_)
        spa = c[1].number_input("Special allowance / month" + sfx, 0.0, key=f"e19{v}", disabled=hr_)
        oth = c[2].number_input("Other allowance / month" + sfx, 0.0, key=f"e20{v}", disabled=hr_)
        own_ot = c[3].toggle("OT rate (off = no OT)", False, key=f"e14t{v}")
        otr = c[3].number_input("OT rate / hour", 0.0, key=f"e14{v}") if own_ot else 0.0
        st.markdown("**💳 Rate cards (optional)** - his OWN rates at a company (e.g. a different Basic there). Add a row per company; blank = his usual value / the company rule. "
                    "You can also add or change cards later in Transfer → 💳 Rate cards.")
        rc_new = st.data_editor(
            pd.DataFrame({"Company": pd.Series([], dtype=str), "Basic": pd.Series([], dtype=float), "Food": pd.Series([], dtype=float),
                          "OT Rate": pd.Series([], dtype=float), "Special Allow": pd.Series([], dtype=float), "Bonus": pd.Series([], dtype=str)}),
            num_rows="dynamic", hide_index=True, use_container_width=True, key=f"e_rc{v}",
            column_config={**_CARD_CFG, "Company": st.column_config.SelectboxColumn("Company", options=cm.name.tolist())})
        c = st.columns(4)
        bill = c[0].number_input("Bill rate / hour (client invoice)", 0.0, key=f"e15{v}")
        ph, jd = c[1].text_input("Phone", key=f"e16{v}"), c[2].date_input("Join date", today(), key=f"e17{v}")
        exp = c[3].date_input("ID expiry", today() + timedelta(days=365), key=f"e18{v}")
        if st.button("💾 Save employee", key=f"esave{v}") and code and name:
            bad_ = emp_conflicts(code, idn, pas)
            for m_ in bad_:
                st.error("🚫 DUPLICATE - not saved: " + m_ + ". To change that person use Edit below.")
            if not bad_:
                save_emp(dict(code=code, name=name, nationality=nat, id_no=idn, passport_no=pas, company_id=pick(cm, co),
                              dept_id=pick(ds, sec), sponsor_id=pick(sp, spn), labour_type=lt, pay_type=pt, pay_mode=pm, bank_amount=bam if pm == "Both" else 0.0,
                              rate=rate, food_allow=0.0 if hr_ else food, special_allow=0.0 if hr_ else spa,
                              other_allow=0.0 if hr_ else oth, ot_rate=otr, bill_rate=bill, phone=ph,
                              join_date=str(jd), id_expiry=str(exp)))
                eid_ = q("SELECT id FROM employees WHERE code=?", (code,))
                if len(eid_):
                    cmap_ = {n_: int(i_) for i_, n_ in zip(cm.id, cm.name)}
                    for _, rw in rc_new.iterrows():
                        if isinstance(rw["Company"], str) and rw["Company"] in cmap_:
                            card_save(int(eid_.id.iloc[0]), cmap_[rw["Company"]], rw["Basic"], rw["Food"], rw["OT Rate"], rw["Special Allow"], rw["Bonus"])
                st.session_state["empv"], st.session_state["flash_emp"] = v + 1, f"Saved {code}"
                st.rerun()
    with st.expander("📥 Bulk import employees (Excel / CSV)"):
        _import_employees()
    n_act_, n_dea_ = len(emp_df(True)), len(emp_df(False))
    lst_ = st.radio("Employee list", [f"✅ Active list ({n_act_})", f"⛔ Deactive list ({n_dea_})"], horizontal=True, key="emp_list")
    is_dea = lst_.startswith("⛔")
    f = filters("emp")
    df = apply_f(emp_df(False if is_dea else True), *f[2:]).drop(columns=["id", "company_id", "dept_id", "sponsor_id"])
    df["status"] = df.active.map({1: "Active", 0: "Deactive"})
    df["monthly_basic_rate"], df["hr_rate"] = df.rate.where(df.pay_type == "Monthly", 0), df.rate.where(df.pay_type == "Hourly", 0)
    df["current_basic"] = [eff_rate(r_, j_, today()) if p_ == "Monthly" else 0 for r_, j_, p_ in zip(df.rate, df.join_date, df.pay_type)]
    df = df.rename(columns={"id_no": "iqama_id"})[["code", "name", "status", "join_date", "iqama_id", "passport_no", "company", "section",
                                                   "sponsor", "labour_type", "pay_type", "pay_mode", "bank_amount", "monthly_basic_rate", "current_basic",
                                                   "hr_rate", "ot_rate", "food_allow", "special_allow", "other_allow",
                                                   "bill_rate", "nationality", "phone", "id_expiry"]]
    tbl(df)
    download(df, "employees_deactive" if is_dea else "employees", hdr_of(*f[:7]))
    if len(df):
        who_ = st.multiselect("Choose employee(s) to Activate" if is_dea else "Choose employee(s) to Deactivate",
                              (df.code + " - " + df["name"]).tolist(), key="emp_pick_" + ("d" if is_dea else "a"))
        if st.button("✅ Activate (move to Active list)" if is_dea else "⛔ Deactivate (move to Deactive list)", key="emp_act_btn") and who_:
            for x in who_:
                q("UPDATE employees SET active=? WHERE code=?", (1 if is_dea else 0, x.split(" - ")[0]), fetch=False)
            st.session_state["flash_emp"] = f"{len(who_)} employee(s) " + ("activated - now in the Active list" if is_dea else "deactivated - now in the Deactive list")
            st.rerun()
        if not is_dea:
            st.caption("Deactive staff keep all history and reports but no longer appear in the running attendance sheet and lists. "
                       "They stay in the Deactive list until you Activate them again.")

# ---------------- Transfer
elif page == "Transfer":
    st.header("Transfer: Company / Section / Kofil")
    if st.session_state.get("flash_trf"):
        st.success(st.session_state.pop("flash_trf"))
    cm, ds, sp = q("SELECT * FROM companies"), q("SELECT * FROM departments"), q("SELECT * FROM sponsors")
    idof = lambda t, n: None if n.startswith("—") else int(t[t.name == n].id.iloc[0])
    t1, t2, t3, t4 = st.tabs(["➕ New transfer", "📜 Transfer history", "📄 Employee document", "💳 Rate cards"])
    with t1:
        f = filters("trn")
        allr = emp_df()
        e = apply_f(allr, *f[2:])
        opts = [f"{r.code} - {r['name']}  ({r.company or '-'} / {r.section or '-'} / {r.sponsor or '-'})" for _, r in e.iterrows()]
        tv = st.session_state.get("trfv", 0)
        sel = st.multiselect("Employees to transfer (use the filters above to narrow the list)", opts, key=f"trf_e{tv}")
        c = st.columns(4)
        day = c[0].date_input("Effective date", today(), key=f"trf_d{tv}")
        nco = c[1].selectbox("New company", ["— no change"] + cm.name.tolist(), key=f"trf_c{tv}")
        nse = c[2].selectbox("New section", ["— no change"] + ds.name.tolist(), key=f"trf_s{tv}")
        nsp = c[3].selectbox("New Sponsor / Kofil", ["— no change"] + sp.name.tolist(), key=f"trf_k{tv}")
        note = st.text_input("Note (reason / letter no.)", key=f"trf_n{tv}")
        upd = st.checkbox("Also move attendance already saved from the effective date onward", True, key=f"trf_u{tv}")
        rc_ed = None
        if sel and nco != "— no change":
            with st.expander(f"💳 Rate card at {nco} (optional) - his OWN Basic / Food / OT Rate / Special Allow / Bonus there; blank = his usual value", expanded=True):
                codes = [s_.split(" - ")[0] for s_ in sel]
                ex_ = q("""SELECT e.code AS Code, r.basic AS Basic, r.food AS Food, r.ot_rate AS "OT Rate", r.special AS "Special Allow", COALESCE(r.bonus,'') AS Bonus
                           FROM emp_rates r JOIN employees e ON e.id=r.emp_id WHERE r.company_id=?""", (idof(cm, nco),))
                base = pd.DataFrame({"Code": codes, "Name": [allr[allr.code == c_]["name"].iloc[0] for c_ in codes]})
                base = base.merge(ex_, how="left", on="Code")
                for c_ in ("Basic", "Food", "OT Rate", "Special Allow"):
                    base[c_] = pd.to_numeric(base[c_], errors="coerce")
                base["Bonus"] = base["Bonus"].fillna("")
                rc_ed = st.data_editor(base, hide_index=True, disabled=["Code", "Name"], column_config=_CARD_CFG, use_container_width=True,
                                       key=f"trf_rc{tv}_{abs(hash(tuple(codes)))}_{nco}")
        if st.button("🔁 Transfer selected employees", key=f"trf_go{tv}"):
            co_, se_, sp_ = idof(cm, nco), idof(ds, nse), idof(sp, nsp)
            if not sel:
                st.warning("Select at least one employee.")
            elif co_ is None and se_ is None and sp_ is None:
                st.warning("Choose a new company, section or kofil.")
            else:
                for s_ in sel:
                    do_transfer(allr[allr.code == s_.split(" - ")[0]].iloc[0], co_, se_, sp_, day, note, upd)
                if rc_ed is not None and co_ is not None:
                    for _, rw in rc_ed.iterrows():
                        card_save(int(allr[allr.code == rw["Code"]].id.iloc[0]), co_, rw["Basic"], rw["Food"], rw["OT Rate"], rw["Special Allow"], rw["Bonus"], eff=str(day))
                st.session_state["trfv"], st.session_state["flash_trf"] = tv + 1, f"Transferred {len(sel)} employee(s)"
                st.rerun()
    with t2:
        f = filters("trh")
        df = trf_df(f[0], f[1], f[2:]).drop(columns=["id"])
        tbl(df)
        download(df, "transfer_history", hdr_of(*f[:7]))
        st.caption("Edit or delete a history line in the section at the bottom of this page.")
    with t3:
        allr = emp_df()
        who = st.selectbox("Employee", ["—"] + (allr.code + " - " + allr["name"]).tolist(), key="trf_who")
        if who != "—":
            r = allr[allr.code == who.split(" - ")[0]].iloc[0]
            ev, wk = emp_history(r)
            prof = pd.DataFrame([{"Code": r.code, "Name": r["name"], "Iqama ID": r.id_no or "", "Passport No": r.passport_no or "",
                                  "Nationality": r.nationality, "Join date": r.join_date, "Pay type": r.pay_type,
                                  "Labour": r.labour_type, "Current company": r.company or "-",
                                  "Current section": r.section or "-", "Current kofil": r.sponsor or "-"}])
            st.subheader("Profile")
            tbl(prof, False)
            st.subheader("Joined / transfers")
            tbl(ev, False)
            st.subheader("Where he worked (from attendance)")
            tbl(wk)
            try:
                st.download_button("🖨 Employee document PDF (print)",
                                   doc_pdf(f"Employee document - {r.code} {r['name']}", f"Printed {today()}",
                                           [("Profile", prof), ("Joined / transfers", ev),
                                            ("Where he worked (company / section / kofil)", add_total(wk))],
                                           appr=approvers(Hdr(""), pd.DataFrame({"Sponsor": [r.sponsor or ""]}))),
                                   f"employee_{r.code}.pdf", "application/pdf", key="trf_pdf",
                                   on_click=_act, args=("Employee document PDF", f"{r.code} {r['name']}", "employees"))
            except ImportError:
                st.caption("pip install reportlab")

    with t4:
        st.caption("A rate card is a worker's OWN rates at one company (Basic, Food, OT Rate, Special Allow, Bonus Yes / No). Blank = his usual value / the company rule. "
                   "When he is transferred, the rates of the company he works at that day are used - going back to an old company uses that company's card again. "
                   "Bonus: Yes / No beats the section and company rule; blank follows them. The yearly increment counts from the JOINING date and is added to the basic of the place.")
        rv = st.session_state.get("rcv", 0)
        if st.session_state.get("flash_rc"):
            st.success(st.session_state.pop("flash_rc"))
        if not len(cm):
            st.info("Add a company in Setup first.")
        else:
            rco = st.selectbox("Company", ["Select"] + cm.name.tolist(), key="rc_co")
            if rco == "Select":
                st.info("Choose a Company to see and edit its rate cards (the Excel import below works for all companies).")
            else:
                cid_ = int(cm[cm.name == rco].id.iloc[0])
                cur = q("""SELECT e.code AS Code, e.name AS Name, r.basic AS Basic, r.food AS Food, r.ot_rate AS "OT Rate", r.special AS "Special Allow",
                                  COALESCE(r.bonus,'') AS Bonus FROM emp_rates r JOIN employees e ON e.id=r.emp_id WHERE r.company_id=? ORDER BY e.code""", (cid_,))
                for c_ in ("Basic", "Food", "OT Rate", "Special Allow"):
                    cur[c_] = pd.to_numeric(cur[c_], errors="coerce")
                st.markdown(f"**Cards at {rco}: {len(cur)}**  (add a row at the bottom: type the worker's Code)")
                sk_, ek_ = f"rc_df{cid_}_{rv}", f"rc_ek{cid_}_{rv}"
                if sk_ not in st.session_state:
                    st.session_state[sk_] = cur
                ed = st.data_editor(st.session_state[sk_], num_rows="dynamic", hide_index=True, disabled=["Name"], column_config=_CARD_CFG,
                                    use_container_width=True, key=f"rc_ed{cid_}_{rv}_{st.session_state.get(ek_, 0)}")
                _nmap = {str(c_): (n_ or "") for c_, n_ in zip(emp_df().code, emp_df()["name"])}
                _newn = ed["Code"].map(lambda c_: "" if pd.isna(c_) else _nmap.get(str(c_).strip(), ""))
                if not (ed["Name"].fillna("") == _newn).all():      # a Code was typed: show his Name at once
                    ed = ed.copy()
                    ed["Name"] = _newn
                    st.session_state[sk_] = ed.reset_index(drop=True)
                    st.session_state[ek_] = st.session_state.get(ek_, 0) + 1
                    st.rerun()
                if st.button("💾 Save rate cards", key=f"rc_sv{rv}"):
                    allr, done, bad, keep = emp_df(), 0, [], set()
                    for _, rw in ed.iterrows():
                        code = "" if pd.isna(rw["Code"]) else str(rw["Code"]).strip()
                        if not code:
                            continue
                        er = allr[allr.code == code]
                        if er.empty:
                            bad.append(code)
                            continue
                        keep.add(code)
                        card_save(int(er.id.iloc[0]), cid_, rw["Basic"], rw["Food"], rw["OT Rate"], rw["Special Allow"], rw["Bonus"])
                        done += 1
                    for code in set(cur.Code) - keep:
                        er = allr[allr.code == code]
                        if len(er):
                            q("DELETE FROM emp_rates WHERE emp_id=? AND company_id=?", (int(er.id.iloc[0]), cid_), fetch=False)
                    if bad:
                        st.error("Unknown Code (not saved): " + ", ".join(bad))
                    else:
                        st.session_state["rcv"], st.session_state["flash_rc"] = rv + 1, f"Saved {done} rate card(s) at {rco}"
                        st.rerun()
            st.markdown("**Excel**: Code, Company, Basic, Food, OT Rate, Special Allow, Bonus (Yes / No). Empty cell = usual value.")
            allc = q("""SELECT e.code AS Code, c.name AS Company, r.basic AS Basic, r.food AS Food, r.ot_rate AS "OT Rate", r.special AS "Special Allow",
                               COALESCE(r.bonus,'') AS Bonus FROM emp_rates r JOIN employees e ON e.id=r.emp_id JOIN companies c ON c.id=r.company_id
                        ORDER BY c.name, e.code""")
            if allc.empty:
                allc = pd.DataFrame({"Code": ["E001"], "Company": [rco if rco != "Select" else cm.name.iloc[0]], "Basic": [1200.0], "Food": [0.0], "OT Rate": [None], "Special Allow": [None], "Bonus": ["No"]})
            xb = io.BytesIO()
            allc.to_excel(xb, index=False)
            u1, u2 = st.columns(2)
            u1.download_button("⬇ Excel (all rate cards / sample)", xb.getvalue(), "rate_cards.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="rc_dl")
            up = u2.file_uploader("Upload rate cards (.xlsx)", type=["xlsx"], key=f"rc_up{rv}")
            if up is not None and u2.button("⬆ Import rate cards", key=f"rc_imp{rv}"):
                try:
                    x = pd.read_excel(up)
                    x.columns = [str(c_).strip().lower() for c_ in x.columns]
                    need = {"code", "company"}
                    if not need <= set(x.columns):
                        st.error("The sheet needs the columns Code and Company.")
                    else:
                        allr, cmap, done, bad = emp_df(), {n_.lower(): i_ for i_, n_ in zip(cm.id, cm.name)}, 0, []
                        g_ = lambda rw, k: rw.get(k) if k in x.columns else None
                        for _, rw in x.iterrows():
                            code, cn_ = str(rw["code"]).strip(), str(rw["company"]).strip().lower()
                            er = allr[allr.code == code]
                            if er.empty or cn_ not in cmap:
                                bad.append(f"{code} / {rw['company']}")
                                continue
                            card_save(int(er.id.iloc[0]), int(cmap[cn_]), g_(rw, "basic"), g_(rw, "food"), g_(rw, "ot rate"), g_(rw, "special allow"),
                                      "" if pd.isna(g_(rw, "bonus")) else str(g_(rw, "bonus")).strip().capitalize())
                            done += 1
                        if bad:
                            st.error("Not found (skipped): " + ", ".join(bad[:30]))
                        st.session_state["rcv"], st.session_state["flash_rc"] = rv + 1, f"Imported {done} rate card(s)"
                        if not bad:
                            st.rerun()
                except Exception as ex:
                    st.error(f"Could not read the file: {ex}")
        with st.expander("📜 Earlier versions of rate cards (kept when a worker is transferred again with a new card)"):
            hv_ = q("""SELECT e.code AS Code, e.name AS Name, c.name AS Company, COALESCE(h.from_day,'') AS "Valid from", h.until_day AS "Valid until (before)",
                       h.basic AS Basic, h.food AS Food, h.ot_rate AS "OT Rate", h.special AS "Special Allow", COALESCE(h.bonus,'') AS Bonus
                       FROM emp_rate_hist h JOIN employees e ON e.id=h.emp_id JOIN companies c ON c.id=h.company_id ORDER BY e.code, h.until_day""")
            st.caption("Old days are always paid by the card that was valid on that day. The current card is in the table above.")
            if len(hv_):
                tbl(hv_, False)
            else:
                st.info("No earlier versions yet.")

# ---------------- Commission
elif page == "Commission":
    st.header("Commission")
    if st.session_state.get("flash_com"):
        st.success(st.session_state.pop("flash_com"))
    t1, t2 = st.tabs(["➕ Persons & rates", "📊 Commission report"])
    with t1:
        st.caption("Commission = total hours worked by ALL labour under the chosen Company / Section / Sponsor-Kofil "
                   "(All = no limit) x the rate per hour. Add one line per person and scope; edit or delete lines at the "
                   "bottom of this page. Lines of the same person that overlap are added twice, so keep them separate.")
        cm, ds, sp = q("SELECT * FROM companies"), q("SELECT * FROM departments"), q("SELECT * FROM sponsors")
        cv = st.session_state.get("comv", 0)
        c = st.columns(4)
        person, phone = c[0].text_input("Person name", key=f"cm1{cv}"), c[1].text_input("Phone", key=f"cm2{cv}")
        crate, cnote = c[2].number_input("Commission rate per hour", 0.0, key=f"cm3{cv}"), c[3].text_input("Note", key=f"cm4{cv}")
        c = st.columns(4)
        sco = c[0].selectbox("Company", ["All"] + cm.name.tolist(), key=f"cm5{cv}")
        sse = c[1].selectbox("Section", ["All"] + ds.name.tolist(), key=f"cm6{cv}")
        ssp = c[2].selectbox("Sponsor / Kofil", ["All"] + sp.name.tolist(), key=f"cm7{cv}")
        if c[3].button("➕ Add commission line", key=f"cm_add{cv}") and person.strip():
            idf = lambda t, n: None if n == "All" else int(t[t.name == n].id.iloc[0])
            q("INSERT INTO commissions(person,phone,company_id,dept_id,sponsor_id,rate,note,active) VALUES(?,?,?,?,?,?,?,1)",
              (person.strip(), phone, idf(cm, sco), idf(ds, sse), idf(sp, ssp), float(crate), cnote), fetch=False)
            st.session_state["comv"], st.session_state["flash_com"] = cv + 1, f"Added {person.strip()}"
            st.rerun()
        tbl(q("""SELECT k.id, k.person, k.phone, c.name AS company, d.name AS section, s.name AS sponsor, k.rate, k.note,
            CASE WHEN k.active=1 THEN 'Active' ELSE 'Deactive' END AS active
            FROM commissions k LEFT JOIN companies c ON c.id=k.company_id LEFT JOIN departments d ON d.id=k.dept_id
            LEFT JOIN sponsors s ON s.id=k.sponsor_id ORDER BY k.person"""), False)
    with t2:
        f = pay_filters("com")
        rules = q("""SELECT k.id, k.person, k.phone, c.name AS company, d.name AS section, s.name AS sponsor, k.rate, k.note, k.active
            FROM commissions k LEFT JOIN companies c ON c.id=k.company_id LEFT JOIN departments d ON d.id=k.dept_id
            LEFT JOIN sponsors s ON s.id=k.sponsor_id WHERE k.active=1 ORDER BY k.person""")
        shown = False
        for gi, (a, b, cs) in enumerate(st.session_state["_grp_com"]):
            p = calc_payroll(a, b, f[2], f[3], f[4], f[5], cs, f[7], st.session_state["_cyc_com"], False)
            if p.empty or rules.empty:
                continue
            rows = []
            for _, k in rules.iterrows():
                m = p
                for col, val in (("Company", k.company), ("Section", k.section), ("Sponsor", k.sponsor)):
                    if val:
                        m = m[m[col] == val]
                if m.empty:
                    continue
                hrs = float(m["Total Hrs"].sum())
                rows.append({"Person": k.person, "Company": k.company or "All", "Section": k.section or "All",
                             "Kofil": k.sponsor or "All", "Labour": int(m.Code.nunique()), "Total Hrs": round(hrs, 2),
                             "Rate/hr": k.rate, "Commission": round(hrs * k.rate, 2)})
            if not rows:
                continue
            shown = True
            df = pd.DataFrame(rows)
            st.subheader(f"Period {dmy(a)} to {dmy(b)}  -  {', '.join(cs) if cs else 'All companies'}")
            tbl(df)
            st.markdown("**Commission per person**")
            tbl(df.groupby("Person", as_index=False).agg(**{"Total Hrs": ("Total Hrs", "sum"), "Commission": ("Commission", "sum")}))
            download(df, "commission", hdr_of(a, b, f[2], f[3], f[4], f[5], cs), str(gi))
        if not shown:
            st.info("No commission in this period (add lines first, and make sure attendance is marked).")

# ---------------- Setup
elif page == "Setup":
    st.header("Setup: Client companies, Sections, Sponsors / Kofil, Section bonus")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.subheader("Client companies")
        n, v = st.text_input("Company name"), st.text_input("VAT / Tax no")
        cdy = st.number_input("Pay cycle start day (1 = whole month, 21 = 21st to 20th)", 1, 28, 1)
        cmo_ = st.selectbox("Month of the salary is named by (e.g. cycle 21 Nov - 20 Dec)",
                            ["Start date month  (Nov 21 - Dec 20 = November)", "Closing date month  (Nov 21 - Dec 20 = December)"], index=0)
        exm = st.selectbox("Extra-hour pay (a day over N hours pays 1 hour of basic)", ["Off", "Instead of OT", "Plus OT"])
        exh = st.number_input("... N = hours per day", 1.0, 24.0, 10.0)
        k1, k2 = st.columns(2)
        otp = k1.selectbox("OT paid here?", ["Yes", "No"], help="No = no OT money at this company, except workers whose rate card has an OT rate")
        fdp = k2.selectbox("Food paid here?", ["Yes", "No"], help="No = no food at this company, except workers whose rate card has a Food amount")
        k3, k4 = st.columns(2)
        bnp = k3.selectbox("Bonus paid here?", ["Yes", "No"], help="No = no bonus at this company (a section rule or a worker's rate card can still give one)")
        ncd = k4.selectbox("Needs rate card?", ["No", "Yes"], help="Yes = workers here have their own Basic / rates: Payroll warns when a worker has no rate card for this company")
        if st.button("Add company") and n:
            q("INSERT INTO companies(name,vat,cycle_day,cycle_month,exh_mode,exh_hours,ot_paid,food_paid,bonus_paid,need_card) VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",
              (n, v, int(cdy), "Closing" if cmo_.startswith("Closing") else "Start", exm, float(exh), otp, fdp, bnp, ncd), fetch=False); st.rerun()
        tbl(q("SELECT name, vat, cycle_day, cycle_month, exh_mode, exh_hours, COALESCE(ot_paid,'Yes') AS ot_paid, COALESCE(food_paid,'Yes') AS food_paid, "
              "COALESCE(bonus_paid,'Yes') AS bonus_paid, COALESCE(need_card,'No') AS need_card FROM companies"), False)
    with c2:
        st.subheader("Sections")
        n = st.text_input("New section")
        if st.button("Add section") and n:
            q("INSERT INTO departments(name) VALUES(?) ON CONFLICT DO NOTHING", (n,), fetch=False); st.rerun()
        tbl(q("SELECT name FROM departments"), False)
    with c3:
        st.subheader("Sponsors / Kofil")
        n, p_ = st.text_input("Sponsor / Kofil name"), st.text_input("Phone")
        apb = st.text_input("Approved by (name printed at the bottom right of this kofil's documents)")
        if st.button("Add sponsor") and n:
            q("INSERT INTO sponsors(name,phone,approved_by) VALUES(?,?,?) ON CONFLICT DO NOTHING", (n, p_, apb), fetch=False); st.rerun()
        tbl(q("SELECT name, phone, approved_by FROM sponsors"), False)

    st.divider()
    st.subheader("Section bonus (e.g. 100 for heavy work)")
    st.caption("Bonus per Company + Section, paid every month as a fixed amount - it goes in the 'Bonus' column and REPLACES the usual bonus for COMPANY labour of that "
               "company + section (Outside labour gets no bonus at all). Paid in full when the worker has NO absent day. With any absent day the bonus is not paid, and Basic is cut + "
               "the Absent Ded penalty is charged as before (Basic / days of the month x absent days).")
    hc_, hs_ = q("SELECT id, name FROM companies ORDER BY name"), q("SELECT id, name FROM departments ORDER BY name")
    st.caption("Mode 'No bonus' = this section gets NO bonus at all (a worker's own rate-card Yes still pays the usual bonus). "
               "Bonus order: worker's rate card (Yes / No) > this section rule > company 'Bonus paid here?'. "
               "Choose 'All sections' to save the same rule for every section of that company at once (a section you add later needs its own rule).")
    x1, x2, x3, x3b, x4 = st.columns([2, 2, 1.5, 1.6, 1])
    if st.session_state.pop("_hv_reset", False):          # after a save the boxes go back to 'Select'
        st.session_state.pop("hv_co", None), st.session_state.pop("hv_se", None)
    hco = x1.selectbox("Company", ["Select"] + hc_.name.tolist(), index=0, key="hv_co") if len(hc_) else None
    hse = x2.selectbox("Section", ["Select", "All sections"] + hs_.name.tolist(), index=0, key="hv_se") if len(hs_) else None
    hmo = x3b.selectbox("Mode", ["Fixed amount", "No bonus"], key="hv_mo")
    ham = x3.number_input("Bonus per month", 0.0, step=10.0, key="hv_am", disabled=hmo == "No bonus")
    x4.write("")
    if x4.button("Save bonus", key="hv_go") and (hco in (None, "Select") or hse in (None, "Select")):
        st.warning("Choose the Company and the Section (or All sections) first.")
    elif st.session_state.get("hv_go"):
        for sid_ in (hs_.id.tolist() if hse == "All sections" else [hs_[hs_.name == hse].id.iloc[0]]):      # 'All sections' = one rule for every section of the company
            q("INSERT INTO heavy_allow(company_id, dept_id, amount, mode) VALUES(?,?,?,?) ON CONFLICT(company_id, dept_id) DO UPDATE SET amount=excluded.amount, mode=excluded.mode",
              (int(hc_[hc_.name == hco].id.iloc[0]), int(sid_), 0.0 if hmo == "No bonus" else float(ham),
               "No bonus" if hmo == "No bonus" else "Amount"), fetch=False)
        st.session_state["_hv_reset"] = True
        st.rerun()
    tbl(q("""SELECT c.name AS company, d.name AS section, COALESCE(h.mode,'Amount') AS mode, h.amount AS bonus_per_month FROM heavy_allow h
             LEFT JOIN companies c ON c.id=h.company_id LEFT JOIN departments d ON d.id=h.dept_id ORDER BY c.name, d.name"""), False)

    st.divider()
    st.subheader("Extra-hour rule per section (new)")
    st.caption("To CHANGE a rule: pick the same Company + Section here and press Save rule (it updates), or edit / delete it in the Edit / Delete part at the bottom of this page. "
               "For a Company + Section: a day over N hours pays 1 hour of Basic (Basic / (N x days of the month)) in 'Ex Days' / 'Ex.hrs Pay'. "
               "This rule REPLACES the company's Extra-hour setting (Client companies above) for COMPANY labour of that section only. "
               "Sections without a rule here keep the company setting. "
               "Choose 'All sections' to save the same rule for every section of that company at once (a section you add later needs its own rule).")
    e1, e2, e3, e4, e5 = st.columns([2, 2, 2, 1.2, 1])
    if st.session_state.pop("_ex_reset", False):
        st.session_state.pop("ex_co", None), st.session_state.pop("ex_se", None)
    eco = e1.selectbox("Company", ["Select"] + hc_.name.tolist(), index=0, key="ex_co") if len(hc_) else None
    ese = e2.selectbox("Section", ["Select", "All sections"] + hs_.name.tolist(), index=0, key="ex_se") if len(hs_) else None
    emo = e3.selectbox("Mode", ["Off", "Instead of OT", "Plus OT"], key="ex_mo")
    ehr = e4.number_input("N hours", 1.0, 24.0, 10.0, key="ex_hr")
    e5.write("")
    if e5.button("Save rule", key="ex_go") and (eco in (None, "Select") or ese in (None, "Select")):
        st.warning("Choose the Company and the Section (or All sections) first.")
    elif st.session_state.get("ex_go"):
        for sid_ in (hs_.id.tolist() if ese == "All sections" else [hs_[hs_.name == ese].id.iloc[0]]):      # 'All sections' = one rule for every section of the company
            q("INSERT INTO exh_rules(company_id, dept_id, mode, hours) VALUES(?,?,?,?) ON CONFLICT(company_id, dept_id) DO UPDATE SET mode=excluded.mode, hours=excluded.hours",
              (int(hc_[hc_.name == eco].id.iloc[0]), int(sid_), emo, float(ehr)), fetch=False)
        st.session_state["_ex_reset"] = True
        st.rerun()
    tbl(q("""SELECT c.name AS company, d.name AS section, x.mode, x.hours FROM exh_rules x
             LEFT JOIN companies c ON c.id=x.company_id LEFT JOIN departments d ON d.id=x.dept_id ORDER BY c.name, d.name"""), False)

# ---------------- Attendance
elif page == "Attendance":
    st.header("Attendance: P / A / L, normal hours & OT hours")
    cm, ds, sp = q("SELECT * FROM companies"), q("SELECT * FROM departments"), q("SELECT * FROM sponsors")
    cn, sn = dict(zip(cm.id, cm.name)), dict(zip(ds.id, ds.name))
    ci, si = {v: int(k) for k, v in cn.items()}, {v: int(k) for k, v in sn.items()}
    cl, sl, kl = list(cn.values()), list(sn.values()), sp.name.tolist()
    kn = dict(zip(sp.id, sp.name))
    ki = {v: int(k) for k, v in kn.items()}
    c = st.columns([1, 1.2, 1.2, 1.2, 1.1, 0.9, 0.9])
    day = dbox(c[0], "Date", today(), "att_d")
    with c[1]:
        fco = msel("Company *", cl, "att_co", False, "Select (required)")
    with c[2]:
        fsec = msel("Section *", sl, "att_sec", False, "Select (required)")
    with c[3]:
        fspn = msel("Sponsor / Kofil *", kl, "att_spn", False, "Select (required)")
    with c[4]:
        st.markdown('<span class="cb cb-st"></span>', unsafe_allow_html=True)
        pick = st.selectbox("Set status for ALL", ["—"] + list(LBL.values()), key="att_st")
    with c[5]:
        st.markdown('<span class="cb cb-st"></span>', unsafe_allow_html=True)
        hn_pick = st.selectbox("Normal hrs for ALL", ["—", 8, 10, 12], key="att_hn", help="'—' = default from Settings")
    with c[6]:
        st.markdown('<span class="cb cb-st"></span>', unsafe_allow_html=True)
        ho_pick = st.selectbox("OT hrs for ALL", ["—", 0, 1, 2], key="att_ho", help="'—' = default from Settings")
    qs = search_box("🔎 Search name / code / Iqama / passport", "att_q")
    if not (fco and fsec and fspn):
        st.warning("Company, Section and Sponsor / Kofil are mandatory. Select them (or choose 'All') "
                   "to open the attendance sheet.")
    else:
        e = apply_f(emp_df(), eff(fsec, sl), (), (), eff(fspn, kl), eff(fco, cl), qs)
        old = q("SELECT * FROM attendance WHERE day=?", (str(day),))
        dn, do_ = float(S("def_normal")), float(S("def_ot"))
        wkend = day.weekday() == int(S("weekend"))
        hol, hflag = q("SELECT * FROM holidays"), False
        nm = lambda v, d: d.get(int(v), "") if pd.notna(v) else ""
        rows = []
        for _, r in e.iterrows():
            o = old[old.emp_id == r.id]
            h = o.iloc[0] if len(o) else None
            cur = CODE.get(h["status"], "P") if h is not None else None
            g = lambda col, dflt: h[col] if h is not None and pd.notna(h[col]) else dflt
            is_h = hol_rate(hol, str(day), r.company_id, r.dept_id, r.sponsor_id) is not None
            hflag = hflag or is_h
            stt = pick[-1] if pick != "—" else (cur or ("O" if (wkend or is_h) else "P"))
            sv = cur == "P" and stt == "P"
            nh, oh = (float(g("hours", dn)), float(g("ot_hours", 0.0))) if sv else (dn, do_)
            if stt == "P":
                nh = float(hn_pick) if hn_pick != "—" else nh
                oh = float(ho_pick) if ho_pick != "—" else oh
            rows.append({"id": r.id, "Code": r.code, "Name": r["name"], "Iqama ID": r.id_no or "",
                         "Passport No": r.passport_no or "", "Pay Type": r.pay_type, "Labour": r.labour_type,
                         "Sponsor": nm(g("sponsor_id", None), kn) or (r.sponsor or ""), "Company": nm(g("company_id", None), cn) or (r.company or ""),
                         "Section": nm(g("dept_id", None), sn) or (r.section or ""),
                         "OT Rate": ot_rate_of(r.rate, r.pay_type, r.ot_rate, str(day), r.join_date), "Status": LBL[stt],
                         "Normal Hrs": nh, "OT Hrs": oh, "Total Hrs": nh + oh if stt == "P" else 0.0})
        if wkend:
            st.info("This date is the weekend day: everyone starts as O (no work, no pay). Change to P only for those "
                    "who worked - all their hours are then paid as OT.")
        if hflag:
            st.info("Special holiday today for some of these staff: they start as O (no work, no pay). Mark P only for "
                    "those who worked - all their hours are paid at the holiday rate (or their OT rate).")
        ed = st.data_editor(pd.DataFrame(rows).pipe(lambda d: d.insert(0, "S/L", range(1, len(d) + 1)) or d), hide_index=True, use_container_width=True,
                            key=f"att{day}{fco}{fsec}{fspn}{pick}{hn_pick}{ho_pick}{qs}",
                            disabled=["S/L", "id", "Code", "Name", "Iqama ID", "Passport No", "Pay Type", "Labour", "Sponsor",
                                      "OT Rate", "Total Hrs"],
                            column_config={"id": None,
                                           "Company": st.column_config.SelectboxColumn(options=[""] + cl),
                                           "Section": st.column_config.SelectboxColumn(options=[""] + sl),
                                           "Status": st.column_config.SelectboxColumn(options=list(LBL.values()),
                                                                                      help="P=Present, A=Absent, L=Leave, R=Return (paid like leave), O=No work"),
                                           "Normal Hrs": st.column_config.NumberColumn(min_value=0.0, max_value=24.0, step=0.5),
                                           "OT Hrs": st.column_config.NumberColumn(min_value=0.0, max_value=16.0, step=0.5)})
        if len(ed):
            sc = ed.Status.str[-1]
            isp = sc == "P"
            nh_, oh_ = ed["Normal Hrs"].where(isp, 0.0), ed["OT Hrs"].where(isp, 0.0)
            tbl(pd.DataFrame([{"TOTAL": f"TOTAL ({len(ed)} staff)", "P": int(isp.sum()), "A": int((sc == "A").sum()),
                                        "L": int((sc == "L").sum()), "R": int((sc == "R").sum()), "O": int((sc == "O").sum()),
                                        "Normal Hrs": round(nh_.sum(), 2), "OT Hrs": round(oh_.sum(), 2),
                                        "Total Hrs": round((nh_ + oh_).sum(), 2)}]), False)
            sheet = sign(ed.drop(columns=["id"]).assign(Status=sc, **{"Normal Hrs": nh_, "OT Hrs": oh_, "Total Hrs": nh_ + oh_}))
            st.session_state["_monlab"] = f"Attendance date: {day.strftime('%d/%m/%Y')}"
            download(sheet, f"attendance_{day}", hdr_of(str(day), str(day), eff(fsec, sl), (), (), eff(fspn, kl), eff(fco, cl)), "att")
        st.caption("🟢 P = Present (paid), 🟡 L = Leave (paid), 🔵 R = Return (paid like leave, but NO bonus that month), 🔴 A = Absent (basic / days-of-month cut twice: from basic + penalty), ⚪ O = No work (that day's basic is not paid; no penalty, food kept). "
                   "'Set status for ALL' fills every row with the chosen status - then change single rows if needed. "
                   "Normal / OT hours are pre-filled from Settings (default 10 + 2). Total Hrs updates after Save. "
                   "Weekend day: no work = no pay, work = all hours paid as OT.")
        if st.button("💾 Save attendance"):
            for _, r in ed.iterrows():
                code = r.Status[-1]
                pr_ = code == "P"
                q("INSERT INTO attendance(emp_id,day,status,hours,ot_hours,company_id,dept_id,sponsor_id) VALUES(?,?,?,?,?,?,?,?) "
                  "ON CONFLICT(emp_id,day) DO UPDATE SET status=excluded.status,hours=excluded.hours,"
                  "ot_hours=excluded.ot_hours,company_id=excluded.company_id,dept_id=excluded.dept_id,sponsor_id=excluded.sponsor_id",
                  (int(r.id), str(day), REV[code], float(r["Normal Hrs"]) if pr_ else 0.0,
                   float(r["OT Hrs"]) if pr_ else 0.0, ci.get(r.Company), si.get(r.Section), ki.get(r.Sponsor)), fetch=False)
            st.success("Saved")

# ---------------- Bulk Attendance
elif page == "Bulk Attendance":
    st.header("Bulk attendance: many days in one entry")
    st.caption("For when you do not enter attendance every day. Choose the period and Company / Section / Kofil, then change only "
               "the exceptions (A, L, O). Working days start as P with the default hours (Settings); Fridays, special holidays "
               "start as O (saved too); any date, past or future, can be saved. Saved records are shown as they are and are kept unless you change the cell. "
               "A blank cell writes nothing. To delete a record use Attendance > Edit / Delete.")
    cm, ds, sp = q("SELECT * FROM companies"), q("SELECT * FROM departments"), q("SELECT * FROM sponsors")
    cl, sl, kl = cm.name.tolist(), ds.name.tolist(), sp.name.tolist()
    c = st.columns([1, 1, 1.2, 1.2, 1.2, 1.1, 0.9, 0.9])
    d1 = dbox(c[0], "From", today().replace(day=1), "bk_a")
    d2 = dbox(c[1], "To", today(), "bk_b")
    with c[2]:
        fco = msel("Company *", cl, "bk_co", False, "Select (required)")
    with c[3]:
        fsec = msel("Section *", sl, "bk_sec", False, "Select (required)")
    with c[4]:
        fspn = msel("Sponsor / Kofil *", kl, "bk_spn", False, "Select (required)")
    with c[5]:
        st.markdown('<span class="cb cb-st"></span>', unsafe_allow_html=True)
        bpick = st.selectbox("Set status for ALL", ["—", "P", "A", "L", "R", "O"], key="bk_st",
                             help="Fills every cell in the grid with this status (Fridays / holidays too - those who work then are paid by the weekend / holiday rules). "
                                  "Then change single cells if needed.")
    with c[6]:
        st.markdown('<span class="cb cb-st"></span>', unsafe_allow_html=True)
        bhn = st.selectbox("Normal hrs for ALL", ["—", 8, 10, 12], key="bk_hn", help="'—' = default from Settings")
    with c[7]:
        st.markdown('<span class="cb cb-st"></span>', unsafe_allow_html=True)
        bho = st.selectbox("OT hrs for ALL", ["—", 0, 1, 2], key="bk_ho", help="'—' = default from Settings")
    qs = search_box("🔎 Search name / code / Iqama / passport", "bk_q")
    if not (fco and fsec and fspn):
        st.warning("Company, Section and Sponsor / Kofil are mandatory. Select them (or choose 'All') to open the grid.")
    elif d2 < d1 or (d2 - d1).days > 61:
        st.error("Choose a period of 1 to 62 days (From must not be after To).")
    else:
        e = apply_f(emp_df(), eff(fsec, sl), (), (), eff(fspn, kl), eff(fco, cl), qs)
        if len(e) > 400:
            st.warning(f"{len(e)} staff are too many for one grid (maximum 400). Narrow it with Company / Section / Kofil or the search box.")
        elif e.empty:
            st.info("No staff found.")
        else:
            if st.session_state.get("bk_msg"):
                st.success(st.session_state.pop("bk_msg"))
            orig, days, labs, exk, tr = bulk_build(e, d1, d2)
            grid = orig.copy()
            if bpick != "—":
                grid[labs] = bpick      # shown / edited values; "orig" stays what is really saved, so saved cells that differ are rewritten
            grid.insert(0, "S/L", range(1, len(grid) + 1))
            if bhn != "—":
                grid["Normal Hrs/day"] = float(bhn)
            if bho != "—":
                grid["OT Hrs/day"] = float(bho)
            ed = st.data_editor(grid, hide_index=True, use_container_width=True, key=f"bulk{d1}{d2}{fco}{fsec}{fspn}{qs}{bpick}{bhn}{bho}",
                                disabled=["S/L", "id", "Code", "Name", "Iqama ID", "Pay Type", "Company", "Section", "Sponsor"],
                                column_config={"id": None, **{lab: _selcol() for lab in labs}})
            ed = ed.drop(columns=["S/L"])
            tot = {f"{k} days": int((ed[labs] == k).sum().sum()) for k in "PALO"}
            tbl(pd.DataFrame([{"TOTAL": f"TOTAL ({len(ed)} staff)", **tot}]), False)
            rows = bulk_rows(orig, ed, days, labs, exk, tr, e, bhn != "—" or bho != "—")
            n_new = sum(1 for r_ in rows if (r_[0], r_[1]) not in exk)
            if not rows:
                st.warning(f"Nothing to save: {len(exk)} day records in this period are ALREADY saved and nothing was changed. "
                           "Change a cell (or use 'Set status for ALL' with a different status) to save new values.")
            st.info(f"Ready to save: {n_new} new day records and {len(rows) - n_new} changed ones "
                    f"({d1.strftime('%d/%m/%Y')} to {d2.strftime('%d/%m/%Y')}). Normal / OT hours per day come from the two "
                    "columns on the left of the days (change them per person if different).")
            if st.button("💾 Save bulk attendance", key="bk_save") and rows:
                q_many(BULK_SQL, rows)
                st.session_state["bk_msg"] = (f"✅ Saved {len(rows)} day records "
                                              f"({d1.strftime('%d/%m/%Y')} to {d2.strftime('%d/%m/%Y')}).")
                st.rerun()
            sheet = ed.drop(columns=["id"]).copy()
            for k in "PALO":
                sheet[k] = (ed[labs] == k).sum(axis=1)
            st.session_state["_monlab"] = f"Attendance {d1.strftime('%d/%m/%Y')} to {d2.strftime('%d/%m/%Y')}"
            download(sheet, "bulk_attendance", hdr_of(str(d1), str(d2), eff(fsec, sl), (), (), eff(fspn, kl), eff(fco, cl)), "bk")

# ---------------- Leave
elif page == "Leave":
    st.header("Leave")
    e = emp_df()
    with st.expander("➕ New leave request"):
        with st.form("lv"):
            x = st.selectbox("Employee", e.code + " - " + e["name"])
            lt = st.selectbox("Type", ["Annual", "Sick", "Emergency", "Unpaid", "Other"])
            a, b = st.date_input("From", today()), st.date_input("To", today())
            if st.form_submit_button("Submit"):
                eid = int(e[e.code == x.split(" - ")[0]].id.iloc[0])
                q("INSERT INTO leaves(emp_id,ltype,start,\"end\",days,status) VALUES(?,?,?,?,?,'Pending')",
                  (eid, lt, str(a), str(b), (b - a).days + 1), fetch=False); st.rerun()
    d1, d2, sec, lt, pt, spn, co, qs = filters("lv")
    df = q("""SELECT l.id, e.code, e.name, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no, c.name AS company, d.name AS section, s.name AS sponsor, e.labour_type, e.pay_type,
        l.ltype, l.start, l.\"end\", l.days, l.status FROM leaves l JOIN employees e ON e.id=l.emp_id
        LEFT JOIN departments d ON d.id=e.dept_id LEFT JOIN sponsors s ON s.id=e.sponsor_id LEFT JOIN companies c ON c.id=e.company_id
        WHERE l.start<=? AND l.\"end\">=?""", (d2, d1))
    df = apply_f(df, sec, lt, pt, spn, co, qs)
    tbl(df); download(df, "leave", hdr_of(d1, d2, sec, lt, pt, spn, co))
    pend = df[df.status == "Pending"]
    if len(pend):
        i = st.selectbox("Pending request ID", pend.id)
        c = st.columns(2)
        if c[0].button("✅ Approve"):
            r = q("SELECT * FROM leaves WHERE id=?", (int(i),)).iloc[0]
            s = datetime.strptime(r.start, "%Y-%m-%d").date()
            for k in range(int(r.days)):
                q("INSERT INTO attendance(emp_id,day,status,hours) VALUES(?,?,?,0) ON CONFLICT(emp_id,day) "
                  "DO UPDATE SET status=?", (int(r.emp_id), str(s + timedelta(k)),
                  "Absent" if r.ltype == "Unpaid" else "Leave", "Absent" if r.ltype == "Unpaid" else "Leave"),
                  fetch=False)
            q("UPDATE leaves SET status='Approved' WHERE id=?", (int(i),), fetch=False); st.rerun()
        if c[1].button("❌ Reject"):
            q("UPDATE leaves SET status='Rejected' WHERE id=?", (int(i),), fetch=False); st.rerun()

# ---------------- Adjustments
elif page == "Adjustments":
    st.header("Advances, Deductions, Bonus & Allowance")
    e = emp_df()
    with st.form("adj"):
        c = st.columns(5)
        x = c[0].selectbox("Employee", e.code + " - " + e["name"])
        k = c[1].selectbox("Type", ["Advance", "Deduction", "Bonus", "Other Allowance", "Allowance", "Supervisor/Operator", "Foundation Day", "Skill/Villa", "Extra", "Eid Bonus"])
        am = c[2].number_input("Amount", 0.0)
        dy = c[3].date_input("Date", today())
        nt = c[4].text_input("Note")
        if st.form_submit_button("Add"):
            eid = int(e[e.code == x.split(" - ")[0]].id.iloc[0])
            q("INSERT INTO adjustments(emp_id,day,kind,amount,note) VALUES(?,?,?,?,?)",
              (eid, str(dy), k, am, nt), fetch=False)
            st.rerun()
    f = filters("adj")
    df = q("""SELECT a.id, a.day, e.code, e.name, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no, c.name AS company, d.name AS section, s.name AS sponsor, e.labour_type,
        e.pay_type, a.kind, a.amount, a.note FROM adjustments a JOIN employees e ON e.id=a.emp_id
        LEFT JOIN departments d ON d.id=e.dept_id LEFT JOIN sponsors s ON s.id=e.sponsor_id LEFT JOIN companies c ON c.id=e.company_id
        WHERE a.day BETWEEN ? AND ?""", (f[0], f[1]))
    df = apply_f(df, *f[2:])
    tbl(df)
    download(df, "adjustments", hdr_of(*f[:7]))
    rid = st.number_input("Delete entry ID", 0, step=1)
    if st.button("Delete entry") and rid:
        q("DELETE FROM adjustments WHERE id=?", (int(rid),), fetch=False)
        st.rerun()

# ---------------- Users
elif page == "Audit Log":
    st.header("📜 Audit log - who did what")
    st.caption("Every sign in, save, change and delete is recorded automatically with the user name, date and time. "
               "Nobody can edit or delete these lines.")
    c = st.columns([1, 1, 1, 1, 2])
    a1 = c[0].date_input("From", today() - timedelta(days=7), key="al_a")
    a2 = c[1].date_input("To", today(), key="al_b")
    al = q("SELECT ts, usr, action, tbl, detail FROM audit_log WHERE substr(ts,1,10) BETWEEN ? AND ? ORDER BY id DESC LIMIT 20000",
           (str(a1), str(a2)))
    us_f = c[2].multiselect("User", sorted(al.usr.unique().tolist()), key="al_u")
    ac_f = c[3].multiselect("Action", sorted(al.action.unique().tolist()), key="al_ac")
    tx = c[4].text_input("Search (employee, code, text...)", key="al_t")
    if us_f:
        al = al[al.usr.isin(us_f)]
    if ac_f:
        al = al[al.action.isin(ac_f)]
    if tx.strip():
        al = al[al.apply(lambda r_: tx.strip().lower() in " ".join(map(str, r_.values)).lower(), axis=1)]
    sm = al.groupby("usr").agg(Actions=("action", "size"), Last_activity=("ts", "max")).reset_index().rename(columns={"usr": "User", "Last_activity": "Last activity"})
    ch_ = al[~al.action.isin(["Login", "Logout", "Login failed"])].groupby("usr").size()
    sm["Saves / changes / deletes"] = sm.User.map(ch_).fillna(0).astype(int)
    st.subheader("Users")
    st.dataframe(sm.sort_values("Last activity", ascending=False), hide_index=True, use_container_width=True)
    st.subheader(f"Activity ({len(al)} lines)")
    out = al.rename(columns={"ts": "Date & time", "usr": "User", "action": "Action", "tbl": "Menu / table", "detail": "Details"})
    st.dataframe(out, hide_index=True, use_container_width=True, height=520)
    st.download_button("⬇ CSV", out.to_csv(index=False).encode("utf-8-sig"), f"audit_log_{a1}_{a2}.csv", "text/csv", key="al_csv")
elif page == "Users":
    st.header("Users & Roles")
    with st.form("usr"):
        c = st.columns(3)
        u, p_, ro = c[0].text_input("Username"), c[1].text_input("Password", type="password"), \
            c[2].selectbox("Role", ["Admin", "HR", "Manager"])
        if st.form_submit_button("Save / reset password") and u and p_:
            q("INSERT INTO users(username,pw,role) VALUES(?,?,?) ON CONFLICT(username) "
              "DO UPDATE SET pw=excluded.pw, role=excluded.role", (u, pw(p_), ro), fetch=False)
            st.rerun()
    tbl(q("SELECT username, role FROM users"), False)
    others = [x for x in q("SELECT username FROM users").username if x != st.session_state.user]
    d = st.selectbox("Delete user", others)
    if st.button("Delete user") and d:
        q("DELETE FROM users WHERE username=?", (d,), fetch=False)
        st.rerun()

# ---------------- Payroll
elif page == "Payroll":
    st.header("Payroll")
    show_dups()
    f = pay_filters("pay")
    ym_ = st.session_state.get("_ym_pay")
    can_fin_ = role == "Admin" or st.session_state.get("_finok")
    if ym_:
        un_ = snap_units(ym_)
        if len(un_):
            st.success(f"🔒 {ym_}: {int(un_.Workers.sum())} worker(s) are FINALIZED (frozen). Later transfers, rate changes or attendance edits do NOT change them.")
            tbl(un_, False)
        if can_fin_:
            with st.expander("🔒 Finalize / 🔓 Unlock - company and section wise (after you have paid)"):
                st.caption("Choose the Company (and Section). Every worker of it is saved exactly as on screen now, for that company's own pay period of the month. "
                           "Afterwards nothing can change those workers' sheet for this month. Other companies / sections stay open.")
                fcm = q("SELECT name FROM companies ORDER BY name").name.tolist()
                fds = q("SELECT name FROM departments ORDER BY name").name.tolist()
                fc1, fc2 = st.columns(2)
                f_co = fc1.selectbox("Company", ["Select"] + fcm, key="fz_co")
                f_se = fc2.selectbox("Section", ["Select", "All sections"] + fds, key="fz_se")
                if f_co == "Select" or f_se == "Select":
                    st.info("Choose the Company and the Section (or All sections) first.")
                else:
                    f_ok = st.checkbox(f"I have checked the salary sheet - finalize {f_co} / {f_se} for {ym_}", key="fz_ck")
                    if f_ok and st.button("🔒 Finalize now", key="fz_go"):
                        win_ = st.session_state.get("_win_pay") or []
                        cur_ = calc_multi("pay", min(w[0] for w in win_), max(w[1] for w in win_), [] if f_se == "All sections" else [f_se], (), (), (), [f_co], "", True)
                        done_ = set(q("SELECT code FROM payroll_final2 WHERE ym=?", (ym_,))["code"])
                        new_ = cur_[~cur_.Code.isin(done_)]
                        stamp_ = str(datetime.now())[:16]
                        for rw_ in new_.astype(object).where(new_.notna(), None).to_dict("records"):
                            q("INSERT INTO payroll_final2(ym,code,company,section,data,by_user,at_time) VALUES(?,?,?,?,?,?,?) ON CONFLICT(ym, code) DO NOTHING",
                              (ym_, str(rw_["Code"]), str(rw_.get("Company") or ""), str(rw_.get("Section") or ""), json.dumps(rw_, default=str),
                               st.session_state.user, stamp_), fetch=False)
                        _act("Payroll finalized", f"{ym_} | {f_co} / {f_se} | {len(new_)} workers | Net {new_.Net.sum():,.2f}", "payroll")
                        st.session_state["fz_flash"] = f"Finalized {len(new_)} worker(s) of {f_co} / {f_se}" + (f" ({len(cur_) - len(new_)} were already frozen)" if len(cur_) > len(new_) else "")
                        st.rerun()
                    if len(un_):
                        st.markdown("---")
                        st.markdown("**🔄 Update frozen figures from the current data**")
                        st.caption("Nothing is deleted and nothing changes by itself. Press 'Show differences' to see which frozen workers would change, tick the ones you really want to update "
                                   "and apply. The old figures of an updated worker are kept (Payroll history below).")
                        if st.button("🔍 Show differences", key="fz_diff"):
                            st.session_state["fz_diff_on"] = (ym_, f_co, f_se)
                        if st.session_state.get("fz_diff_on") == (ym_, f_co, f_se):
                            win_ = st.session_state.get("_win_pay") or []
                            liv_ = calc_multi("pay", min(w[0] for w in win_), max(w[1] for w in win_), [] if f_se == "All sections" else [f_se], (), (), (), [f_co], "", True, live=True)
                            fr_ = q("SELECT code, data FROM payroll_final2 WHERE ym=? AND company=?" + ("" if f_se == "All sections" else " AND section=?"),
                                    (ym_, f_co) if f_se == "All sections" else (ym_, f_co, f_se))
                            liv_i = {str(r_["Code"]): r_ for r_ in liv_.astype(object).where(liv_.notna(), None).to_dict("records")}
                            rows_ = []
                            for c_, d_ in zip(fr_["code"], fr_["data"]):
                                old_ = json.loads(d_)
                                new_ = liv_i.get(str(c_))
                                if new_ is None:
                                    rows_.append({"Update": False, "Code": c_, "Name": old_.get("Name"), "Changed": "(not in the current sheet)", "Net frozen": old_.get("Net"), "Net now": None, "Difference": None})
                                    continue
                                ch_ = [k for k, v in old_.items() if isinstance(v, (int, float)) and isinstance(new_.get(k), (int, float)) and abs(v - new_[k]) > 0.004]
                                if ch_:
                                    rows_.append({"Update": True, "Code": c_, "Name": old_.get("Name"), "Changed": ", ".join(ch_), "Net frozen": old_.get("Net"),
                                                  "Net now": new_.get("Net"), "Difference": round((new_.get("Net") or 0) - (old_.get("Net") or 0), 2)})
                            if not rows_:
                                st.info(f"No difference: the {len(fr_)} frozen worker(s) of {f_co} / {f_se} have exactly the same figures as the current data, so there is nothing to update."
                                        if len(fr_) else f"Nothing is frozen for {f_co} / {f_se}. Choose the company and section that appear in the 'FINALIZED' list above.")
                            else:
                                ed_f = st.data_editor(pd.DataFrame(rows_), hide_index=True, use_container_width=True, disabled=["Code", "Name", "Changed", "Net frozen", "Net now", "Difference"], key="fz_ed")
                                pick_ = [str(c_) for c_, u_ in zip(ed_f.Code, ed_f.Update) if u_ and str(c_) in liv_i]
                                ap_ck = st.checkbox(f"Yes, update {len(pick_)} worker(s) with the current figures", key="fz_ap_ck")
                                if st.button("✅ Apply update", key="fz_ap", disabled=not ap_ck) and ap_ck:
                                    stamp_ = str(datetime.now())[:16]
                                    for c_ in pick_:
                                        o_ = q("SELECT data, by_user, at_time FROM payroll_final2 WHERE ym=? AND code=?", (ym_, c_))
                                        q("INSERT INTO payroll_final_hist(ym,code,data,by_user,at_time,replaced_by,replaced_at) VALUES(?,?,?,?,?,?,?)",
                                          (ym_, c_, o_["data"][0], o_["by_user"][0], o_["at_time"][0], st.session_state.user, stamp_), fetch=False)
                                        q("UPDATE payroll_final2 SET data=?, by_user=?, at_time=? WHERE ym=? AND code=?",
                                          (json.dumps(liv_i[c_], default=str), st.session_state.user, stamp_, ym_, c_), fetch=False)
                                    _act("Payroll updated", f"{ym_} | {f_co} / {f_se} | {len(pick_)} workers", "payroll")
                                    st.session_state.pop("fz_diff_on", None)
                                    st.session_state["fz_flash"] = f"Updated {len(pick_)} worker(s). Old figures are kept in the history."
                                    st.rerun()
                        if role == "Admin":
                            st.markdown("---")
                            st.markdown("**🗑 Permanently delete frozen figures (Admin only)**")
                            st.caption("For test data or a real mistake: removes the frozen figures of the chosen Company / Section for this month AND their history, for good. "
                                       "The workers' attendance etc. are not touched - their sheet is calculated live again. This cannot be undone.")
                            sel_ = q("SELECT code FROM payroll_final2 WHERE ym=? AND company=?" + ("" if f_se == "All sections" else " AND section=?"),
                                     (ym_, f_co) if f_se == "All sections" else (ym_, f_co, f_se))["code"].tolist()
                            st.write(f"{len(sel_)} frozen worker(s) in {f_co} / {f_se} for {ym_}.")
                            del_ck = st.checkbox(f"Yes, delete the frozen figures of {len(sel_)} worker(s) permanently", key="fz_del_ck") if sel_ else False
                            if sel_ and st.button("🗑 Delete permanently", key="fz_del", disabled=not del_ck) and del_ck:
                                for c_ in sel_:
                                    q("DELETE FROM payroll_final2 WHERE ym=? AND code=?", (ym_, c_), fetch=False)
                                    q("DELETE FROM payroll_final_hist WHERE ym=? AND code=?", (ym_, c_), fetch=False)
                                _act("Payroll frozen figures deleted", f"{ym_} | {f_co} / {f_se} | {len(sel_)} workers", "payroll")
                                st.session_state["fz_flash"] = f"Deleted the frozen figures of {len(sel_)} worker(s) permanently."
                                st.rerun()
                        hh_ = q("""SELECT ym AS Month, code AS Code, by_user AS "Frozen by", at_time AS "Frozen at", replaced_by AS "Replaced by", replaced_at AS "Replaced at"
                                   FROM payroll_final_hist WHERE ym=? ORDER BY replaced_at DESC""", (ym_,))
                        if len(hh_):
                            with st.expander(f"📜 Payroll history - {len(hh_)} replaced figure(s) kept"):
                                tbl(hh_, False)
        elif not len(un_):
            st.info("🔓 This month is not finalized yet. Only the Admin or a user with the 'finalize' permission can freeze it.")
        if st.session_state.get("fz_flash"):
            st.success(st.session_state.pop("fz_flash"))
    shown = False
    for gi, (a, b, cs) in enumerate(st.session_state["_grp_pay"]):
        raw_all = calc_multi("pay", a, b, f[2], f[3], f[4], f[5], cs, f[7], st.session_state["_cyc_pay"])
        nocard_warn()
        raw = pm_filter(raw_all, "pay").reset_index(drop=True)
        _bank_editor(raw_all[~raw_all.Code.isin(set(q("SELECT code FROM payroll_final2 WHERE ym=?", (st.session_state.get("_ym_pay") or "",))["code"]))],
                     a, gi, st.session_state.get("_multi_pay"))
        if raw.empty:
            continue
        shown = True
        df = view_pay(raw)
        st.subheader((f"Period {a} to {b}  -  All companies (each by its own pay cycle)" if st.session_state.get("_multi_pay") else f"Period {a} to {b}  -  {', '.join(cs) if cs else 'All companies'}") + _pm_txt("pay"))
        _act("Payroll sheet created", f"{a} to {b} | {', '.join(cs) if cs else 'All companies'} | {len(raw)} lines | Net total {raw.Net.sum():,.2f} | filters: {hdr_of(a, b, f[2], f[3], f[4], f[5], cs)}",
             "payroll", once=("pay", a, b, tuple(cs), str(f[2:6]), f[7]))
        tbl(df)
        c = st.columns(3)
        c[0].metric("Total Net", f"{raw.Net.sum():,.2f} {cur_}")
        c[1].metric("Company labour", f"{raw[raw.Labour == 'Company'].Net.sum():,.2f} {cur_}")
        c[2].metric("Outside labour", f"{raw[raw.Labour == 'Outside'].Net.sum():,.2f} {cur_}")
        download(df, "payroll", hdr_of(a, b, f[2], f[3], f[4], f[5], cs), str(gi))
        lab_ = (raw.Code + " - " + raw.Name + "").tolist()
        sel = st.selectbox("Payslip for", range(len(lab_)), format_func=lambda i: lab_[i], key=f"pslip{gi}")
        try:
            row = raw.iloc[sel]
            st.download_button("🧾 Download payslip PDF", payslip_pdf(row, a, b), f"payslip_{row.Code}_{a}_{b}.pdf",
                               "application/pdf", key=f"psl_btn{gi}",
                               on_click=_act, args=("Payslip PDF", f"{row.Code} {row.Name} | {a} to {b} | Net {row.Net:,.2f}", "payroll"))
        except ImportError:
            st.info("For payslip PDF run: pip install reportlab")
    if not shown:
        st.info("No attendance in this period.")

# ---------------- Costs
elif page == "Costs":
    st.header("Costs: ID/Iqama, permits, insurance, tickets, medical...")
    e, cm = emp_df(), q("SELECT * FROM companies")
    with st.form("cost"):
        c = st.columns(5)
        x = c[0].selectbox("Employee (optional)", ["-"] + (e.code + " - " + e["name"]).tolist())
        cat = c[1].selectbox("Category", ["ID / Iqama (Juazat)", "Work permit", "Insurance", "Transfer", "Muqeem / Monduf fee",
                                          "Exit re-entry", "Passport", "Medical", "Vacation ticket", "GOSI", "Other"])
        co_ = c[2].selectbox("Client company", ["Select"] + cm.name.tolist())
        am, dy = c[3].number_input("Amount", 0.0), c[4].date_input("Date", today())
        nt = st.text_input("Note")
        if st.form_submit_button("Add"):
            eid = None if x == "-" else int(e[e.code == x.split(" - ")[0]].id.iloc[0])
            cid = None if co_ in ("-", "Select") else int(cm[cm.name == co_].id.iloc[0])
            q("INSERT INTO costs(day,category,emp_id,company_id,amount,note) VALUES(?,?,?,?,?,?)",
              (str(dy), cat, eid, cid, am, nt), fetch=False); st.rerun()
    f = filters("cost")
    df = q("""SELECT x.id, x.day, x.category, e.code, e.name, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no, c.name AS company, d.name AS section, s.name AS sponsor,
        e.labour_type, e.pay_type, x.amount, x.note FROM costs x LEFT JOIN employees e ON e.id=x.emp_id
        LEFT JOIN companies c ON c.id=x.company_id LEFT JOIN departments d ON d.id=e.dept_id
        LEFT JOIN sponsors s ON s.id=e.sponsor_id WHERE x.day BETWEEN ? AND ?""", (f[0], f[1]))
    df = apply_f(df, *f[2:])
    tbl(df)
    tbl(df.groupby("category").amount.sum().reset_index())
    download(df, "costs", hdr_of(*f[:7]))
    rid = st.number_input("Delete cost ID", 0, step=1)
    if st.button("Delete cost") and rid:
        q("DELETE FROM costs WHERE id=?", (int(rid),), fetch=False); st.rerun()

# ---------------- Invoices
elif page == "Invoices":
    st.header("Client invoices & company-wise profit")
    f = pay_filters("inv")
    vat, shown = float(S("vat_pct")), False
    for gi, (a, b, cs) in enumerate(st.session_state["_grp_inv"]):
        p = calc_payroll(a, b, f[2], f[3], f[4], f[5], cs, f[7], st.session_state["_cyc_inv"], False)
        if p.empty:
            continue
        shown = True
        st.subheader(f"Period {a} to {b}  -  {', '.join(cs) if cs else 'All companies'}")
        g = p.groupby("Company").agg(Labour=("Code", "nunique"), Hours=("Total Hrs", "sum"), Invoice=("Invoice", "sum"),
                                     Payroll=("Net", "sum")).reset_index()
        cost = q("""SELECT COALESCE(c.name,'-') AS \"Company\", SUM(x.amount) AS \"Costs\" FROM costs x
            LEFT JOIN companies c ON c.id=x.company_id WHERE x.day BETWEEN ? AND ? GROUP BY 1""", (a, b))
        g = g.merge(cost, how="left", on="Company").fillna({"Costs": 0})
        g["VAT"] = g.Invoice * vat / 100
        g["Invoice + VAT"] = g.Invoice + g.VAT
        g["Profit"] = g.Invoice - g.Payroll - g.Costs
        g = g.round(2)
        _act("Invoice / profit sheet created", f"{a} to {b} | {', '.join(cs) if cs else 'All companies'} | {len(g)} rows | Invoice {g.Invoice.sum():,.2f}",
             "invoices", once=("inv", a, b, tuple(cs), str(f[2:6])))
        tbl(g)
        c = st.columns(3)
        c[0].metric("Invoice (ex VAT)", f"{g.Invoice.sum():,.2f} {cur_}")
        c[1].metric("Payroll + costs", f"{g.Payroll.sum() + g.Costs.sum():,.2f} {cur_}")
        c[2].metric("Profit / Loss", f"{g.Profit.sum():,.2f} {cur_}")
        download(g, "company_profit", hdr_of(a, b, f[2], f[3], f[4], f[5], cs), str(gi))
        who = st.selectbox("Invoice detail for company", g.Company, key=f"inv_w{gi}")
        d = p[p.Company == who][["Name", "Iqama ID", "Passport No", "Section", "Total Hrs", "Invoice"]].copy()
        d["Rate/hr"] = (d.Invoice / d["Total Hrs"].where(d["Total Hrs"] > 0)).round(2)
        tbl(d)
        download(d, "invoice_" + who.replace(" ", "_"), hdr_of(a, b, f[2], f[3], f[4], f[5], cs), str(gi))
    if not shown:
        st.info("No attendance in this period.")

# ---------------- Import
# ---------------- Reports
elif page == "Reports":
    st.header("Reports ")
    kinds = ["Attendance detail", "Attendance summary", "Attendance sheet (P/A/L)", "Work history (where worked)"]
    if role != "Manager" or _restricted:      # a user whose menus the Admin chose himself (Settings > User access) gets every report of the Reports menu
        kinds += ["Payroll sheet", "Company-wise", "Section-wise", "Kofil-wise", "Company x Kofil matrix",
                  "Hours (hourly basis)", "Transfer history", "ID / Iqama expiry", "EOSB provision"]
    kind = st.selectbox("Report", kinds)
    f = pay_filters("rep")
    cyc_ = st.session_state["_cyc_rep"]

    def report_df(kind, f):
        d1, d2 = f[0], f[1]

        def split(p, g):
            out = []
            for k, x in p.groupby(g):
                c_, o_ = x[x.Labour == "Company"], x[x.Labour == "Outside"]
                out.append({g: k, "Com. Persons": c_.Code.nunique(), "Com. Cash": c_.Cash.sum(), "Com. Bank": c_.Bank.sum(),
                            "Com. Subtotal": c_.Net.sum(), "Out Persons": o_.Code.nunique(), "Out Cash": o_.Cash.sum(),
                            "Out Bank": o_.Bank.sum(), "Out Subtotal": o_.Net.sum(), "Total": x.Net.sum()})
            return pd.DataFrame(out)

        J = """LEFT JOIN companies c ON c.id=a.company_id LEFT JOIN companies c0 ON c0.id=e.company_id
            LEFT JOIN departments d ON d.id=a.dept_id LEFT JOIN departments d0 ON d0.id=e.dept_id
            LEFT JOIN sponsors s ON s.id=COALESCE(a.sponsor_id,e.sponsor_id) WHERE a.day BETWEEN ? AND ?"""
        if kind == "Attendance detail":
            df = q("""SELECT a.day, e.code, e.name, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no,
                COALESCE(c.name,c0.name) AS company, COALESCE(d.name,d0.name) AS section, s.name AS sponsor, e.labour_type,
                e.pay_type, a.status, COALESCE(a.hours,0) AS normal_hrs, COALESCE(a.ot_hours,0) AS ot_hrs,
                COALESCE(a.hours,0)+COALESCE(a.ot_hours,0) AS total_hrs FROM attendance a JOIN employees e ON e.id=a.emp_id
                """ + J + " ORDER BY a.day", (d1, d2))
            df = apply_f(df, *f[2:])
            df["status"] = df.status.replace({"Off": "No Work"})
            df = sign(df)
        elif kind == "Attendance sheet (P/A/L)":
            df = q("""SELECT e.code, e.name, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no,
                COALESCE(c.name,c0.name,'-') AS company, COALESCE(d.name,d0.name,'-') AS section, s.name AS sponsor,
                e.labour_type, e.pay_type, e.rate AS rate, e.ot_rate AS ot_rate, e.join_date AS join_date, a.day, a.status, a.hours,
                COALESCE(a.ot_hours,0) AS ot FROM attendance a JOIN employees e ON e.id=a.emp_id """ + J, (d1, d2))
            df = apply_f(df, *f[2:])
            if len(df):
                wk = pd.to_datetime(df.day).dt.weekday == int(S("weekend"))
                pre, hh = df.status == "Present", df.hours.fillna(0)
                df["nh"] = hh.where(pre & ~wk, 0)
                df["oh"] = df.ot.where(pre & ~wk, 0) + (hh + df.ot).where(pre & wk, 0)
                df["c"], df["d"] = df.status.map(CODE).fillna("?"), df.day
                rt = {x.code: ot_rate_of(x.rate, x.pay_type, x.ot_rate, d2, x.join_date) for x in df.drop_duplicates("code").itertuples()}
                ix = ["code", "name", "iqama_id", "passport_no", "pay_type", "company", "section"]
                grid = df.pivot_table(index=ix, columns="d", values="c", aggfunc="first").fillna("")
                grid.columns = [f"{c_[5:]}\n{date.fromisoformat(c_).strftime('%a')}" for c_ in grid.columns]      # 11-21 + (new line) Sat
                tot = df.groupby(ix).agg(P=("c", lambda x: (x == "P").sum()), A=("c", lambda x: (x == "A").sum()),
                                         L=("c", lambda x: (x == "L").sum()), R=("c", lambda x: (x == "R").sum()), No_Work=("c", lambda x: (x == "O").sum()), Normal_Hrs=("nh", "sum"), OT_Hrs=("oh", "sum"))
                tot["Total_Hrs"] = tot.Normal_Hrs + tot.OT_Hrs
                tot["OT_Rate"] = [rt[i[0]] for i in tot.index]
                tot["OT_Amount"] = (tot.OT_Hrs * tot.OT_Rate).round(2)
                if role == "Manager" and not _restricted:
                    tot = tot.drop(columns=["OT_Rate", "OT_Amount"])
                df = sign(grid.join(tot).reset_index())
        elif kind == "Work history (where worked)":
            df = q("""SELECT e.code, e.name, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no,
                COALESCE(c.name,c0.name,'-') AS company, COALESCE(d.name,d0.name,'-') AS section, COALESCE(s.name,'-') AS sponsor,
                e.labour_type, e.pay_type, MIN(a.day) AS from_day, MAX(a.day) AS to_day, SUM(CASE WHEN a.status='Present' THEN 1 ELSE 0 END) AS days_present,
                SUM(CASE WHEN a.status='Leave' THEN 1 ELSE 0 END) AS days_leave, SUM(CASE WHEN a.status='Return' THEN 1 ELSE 0 END) AS days_return, SUM(CASE WHEN a.status='Absent' THEN 1 ELSE 0 END) AS days_absent, SUM(CASE WHEN a.status='Off' THEN 1 ELSE 0 END) AS days_no_work,
                SUM(COALESCE(a.hours,0)) AS normal_hrs, SUM(COALESCE(a.ot_hours,0)) AS ot_hrs
                FROM attendance a JOIN employees e ON e.id=a.emp_id """ + J + " GROUP BY e.id, 5, 6, 7 ORDER BY e.code, from_day", (d1, d2))
            df = apply_f(df, *f[2:])
            df["normal_hrs"], df["ot_hrs"] = df.normal_hrs.astype(float).round(2), df.ot_hrs.astype(float).round(2)
            df["total_hrs"] = df.normal_hrs + df.ot_hrs
        elif kind == "Transfer history":
            df = trf_df(d1, d2, f[2:]).drop(columns=["id"])
        elif kind == "ID / Iqama expiry":
            e = apply_f(emp_df(), *f[2:])
            x = e.id_expiry.fillna("")
            df = e[(x >= d1) & (x <= d2) & (x != "")][["code", "name", "id_no", "passport_no", "company", "section", "sponsor",
                                                        "id_expiry"]].rename(columns={"id_no": "iqama_id"}).sort_values("id_expiry")
            df = sign(df)
        elif kind == "EOSB provision":
            out = []
            for _, r in apply_f(emp_df(), *f[2:]).iterrows():
                y, w, a_ = eosb(r, date.fromisoformat(d2))
                out.append({"Code": r.code, "Name": r["name"], "Iqama ID": r.id_no or "", "Passport No": r.passport_no or "",
                            "Company": r.company, "Section": r.section, "Sponsor": r.sponsor, "Join date": r.join_date,
                            "Years": y, "Monthly wage": w, "EOSB due": a_})
            df = sign(pd.DataFrame(out))
        else:
            p = pm_filter(calc_multi("rep", *f, cyc=cyc_), "rep").reset_index(drop=True)
            nocard_warn()
            if kind == "Attendance summary":
                df = sign(p[["Code", "Name", "Iqama ID", "Passport No", "Company", "Section", "Sponsor", "Labour", "Pay", "Days",
                             "Leave", "Return", "Absent", "No Work", "Normal Hrs", "OT Hrs", "Wknd Hrs", "Hol Hrs", "Total Hrs"]])
            elif kind == "Payroll sheet":
                df = view_pay(p)
            elif kind == "Hours (hourly basis)":
                df = sign(p[p.Pay == "Hourly"][["Code", "Name", "Iqama ID", "Passport No", "Company", "Section", "Sponsor",
                                                "Hr Rate", "OT Rate", "Normal Hrs", "OT Hrs", "Wknd Hrs", "Hol Hrs", "Total Hrs", "Net"]])
            elif kind == "Company x Kofil matrix":
                df = p.pivot_table(index="Company", columns="Sponsor", values="Net", aggfunc="sum", fill_value=0).reset_index() if len(p) else p
            elif kind == "Kofil-wise":
                df = kofil_df(p, f[5])
            else:
                df = split(p, {"Company-wise": "Company", "Section-wise": "Section"}[kind])
        return df

    shown = False
    for gi, (a, b, cs) in enumerate(st.session_state["_grp_rep"]):
        fi = (a, b, f[2], f[3], f[4], f[5], cs, f[7])
        df = report_df(kind, fi)
        if df.empty:
            continue
        shown = True
        _act("Report created", f"{kind} | {a} to {b} | {', '.join(cs) if cs else 'All companies'} | {len(df)} rows | {hdr_of(*fi[:7])}",
             "reports", once=("rep", kind, str(fi)))
        st.subheader(f"{kind}  |  Period {a} to {b}  -  {', '.join(cs) if cs else 'All companies'}" + _pm_txt("rep"))
        if kind == "Kofil-wise":
            kofil_show(df, hdr_of(*fi[:7]), str(gi))
            continue
        tbl(df)
        download(df, kind.replace(" ", "_").replace("(", "").replace(")", "").replace("/", ""), hdr_of(*fi[:7]), str(gi))
    if not shown:
        st.info("No data in this period.")

# ---------------- Settings
elif page == "Settings":
    st.header("Settings")
    st.info("**Pay rules in this software**  \n"
            "• **Special allowance** is a FIXED monthly amount: no reduction for absence, no penalty, no deduction.  \n"
            "• **Food and Other allowance** follow the working days (days - Fridays - special holidays).  \n"
            "• **Absence:** each absent day cuts basic / total days of the month (30 or 31) from the basic AND the same amount again as a penalty (basic only; no division by working days).  \n"
            "• **Bonus** for a full month = basic / total days of the month.  \n"
            "• **No work (O):** that day's basic is not paid, but no penalty and no food / allowance deduction.  \n"
            "• **Extra-hour pay** (set per company in Setup): a day over N hours pays 1 hour of basic = basic / (N x days of the month).  \n"
            "• **Basic increase:** the monthly basic grows by the amount below after every completed period of service from the joining date.")
    st.caption("🔒 The Lock date is in the navigation bar (left). Give a user the right to change it in User access below.")
    with st.form("set"):
        co = st.text_input("Company name", S("company"))
        cu = st.text_input("Currency", S("currency"))
        tzs = sorted(available_timezones())
        tz = st.selectbox("Time zone", tzs, tzs.index(S("timezone")))
        sh = st.number_input("Standard hours/day", 1.0, 24.0, float(S("std_hours")))
        wd = st.number_input("Working days/month (only for EOSB of hourly staff; monthly salary days are automatic)", 1.0, 31.0, float(S("work_days")))
        ot = st.number_input("Overtime multiplier", 1.0, 5.0, float(S("ot_mult")))
        df_ = st.selectbox("Date format", ["%d-%m-%Y", "%Y-%m-%d", "%m/%d/%Y"])
        gp = st.number_input("GOSI employee deduction % (0 = off)", 0.0, 100.0, float(S("gosi_pct")))
        gn = st.text_input("GOSI applies to nationality", S("gosi_nat"))
        vp = st.number_input("VAT % on client invoices", 0.0, 100.0, float(S("vat_pct")))
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        wk = st.selectbox("Weekend OT day (hours worked this day are paid at OT rate)", days, int(S("weekend")))
        dn = st.number_input("Default normal hours (auto-filled in Attendance)", 0.0, 24.0, float(S("def_normal")))
        do_ = st.number_input("Default OT hours (auto-filled in Attendance)", 0.0, 16.0, float(S("def_ot")))
        iy = st.number_input("Basic increase: after every how many years of service", 0, 20, int(float(S("inc_years"))))
        ia = st.number_input("Basic increase: amount added to the monthly basic (0 = off)", 0.0, 100000.0, float(S("inc_amount")))
        ir = st.selectbox("Repeat the increase after every such period? (No = only once)", ["Yes", "No"], 0 if S("inc_repeat") == "Yes" else 1)
        _isn = _inc_since() or date(2026, 11, 27)
        ifr = None
        if st.session_state.get("role") == "Admin":      # only the Admin can change the auto-locked cut-off date
            ifr = st.date_input("Auto increase cut-off date (locked automatically on first use; only Admin can change it): workers who have ALREADY "
                                "completed the years above on this date get NO automatic increase; workers who complete them after this date get it", _isn)
        else:
            st.caption(f"Automatic basic increase starts only for workers who complete the years AFTER {_isn.strftime('%d/%m/%Y')} "
                       "(locked automatically; only the Admin can change it).")
        bk = st.selectbox("Show the Bulk Attendance menu (enter many days at once)", ["Yes", "No"], 0 if S("bulk_on") == "Yes" else 1)
        c = st.columns(2)
        mon = c[0].selectbox("Dashboard scrolling text (ON / OFF)", ["Yes", "No"], 0 if S("marquee_on") == "Yes" else 1)
        mtx = c[1].text_input("Dashboard scrolling text", S("marquee_text"))
        if st.form_submit_button("Save"):
            for k, v in dict(company=co, currency=cu, timezone=tz, std_hours=sh, work_days=wd,
                             ot_mult=ot, date_fmt=df_, gosi_pct=gp, gosi_nat=gn, vat_pct=vp, weekend=days.index(wk), def_normal=dn, def_ot=do_, inc_years=iy, inc_amount=ia, inc_repeat=ir, bulk_on=bk, marquee_on=mon, marquee_text=mtx, **({"inc_from": str(ifr)} if ifr else {})).items():
                q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)), fetch=False)
            st.success("Saved"); st.rerun()
    st.divider()
    st.subheader("Logo & print look")
    st.caption("The logo and these colours are used automatically on the header of EVERY printed page / PDF "
               "(reports, payroll, invoices, payslips). Change them here once - everything follows.")
    lc = st.columns([2, 1, 1])
    up = lc[0].file_uploader("Company logo (PNG / JPG)", type=["png", "jpg", "jpeg"], key=f"logo_up{st.session_state.get('logo_v', 0)}")
    lpos = lc[1].selectbox("Logo position on the page header", ["Left", "Center", "Right"],
                           ["Left", "Center", "Right"].index(S("logo_pos")) if S("logo_pos") in ("Left", "Center", "Right") else 0)
    lhh = lc[2].number_input("Logo height (pt)", 15, 120, int(float(S("logo_h") or 40)), 5)
    tc = st.columns(3)
    lt1 = tc[0].text_input("Logo text 1 (pink badge) - leave empty = not shown", S("logo_t1"))
    lt2 = tc[1].text_input("Logo text 2 (main line) - leave empty = not shown", S("logo_t2"))
    lt3 = tc[2].text_input("Logo text 3 (small line) - leave empty = not shown", S("logo_t3"))
    st.caption("Logo text size (pt) and colour - 0 = automatic size (follows the logo height).")
    sc = st.columns(3)
    ls1 = sc[0].number_input("Text 1 size (pt)", 0.0, 60.0, float(S("logo_s1") or 0), 0.5)
    ls2 = sc[1].number_input("Text 2 size (pt)", 0.0, 60.0, float(S("logo_s2") or 0), 0.5)
    ls3 = sc[2].number_input("Text 3 size (pt)", 0.0, 60.0, float(S("logo_s3") or 0), 0.5)
    kc = st.columns(4)
    lc1 = kc[0].color_picker("Text 1 badge colour", S("logo_c1"))
    lc1t = kc[1].color_picker("Text 1 letter colour", S("logo_c1t"))
    lc2 = kc[2].color_picker("Text 2 colour", S("logo_c2"))
    lc3 = kc[3].color_picker("Text 3 colour", S("logo_c3"))
    st.caption("Top lines of the printed sheet: 1 = company name, 2 = Sponsor, 3 = 'For the month of'. Size 0 = automatic.")
    hdv = {}
    fams_ = font_families()
    for n_, nm_ in ((1, "Company line"), (2, "Sponsor line"), (3, "Month line")):
        hc_ = st.columns([2, 1, 1, 1])
        cur_ = S(f"hd{n_}_font") or "Helvetica"
        hdv[f"hd{n_}_font"] = hc_[0].selectbox(f"{nm_} - font", fams_, fams_.index(cur_) if cur_ in fams_ else 0, key=f"hdf{n_}")
        hdv[f"hd{n_}_size"] = hc_[1].number_input(f"{nm_} - size (pt)", 0.0, 60.0, float(S(f"hd{n_}_size") or 0), 0.5, key=f"hds{n_}")
        hdv[f"hd{n_}_color"] = hc_[2].color_picker(f"{nm_} - colour", S(f"hd{n_}_color") or "#000000", key=f"hdc{n_}")
        hdv[f"hd{n_}_bold"] = "Yes" if hc_[3].checkbox("Bold", (S(f"hd{n_}_bold") or "Yes") == "Yes", key=f"hdb{n_}") else "No"
    st.caption("Table of the printed sheet: text font / size / colour, a separate font for the money figures, and the heading row font and size "
               "(heading size is a % of the text size). Text size 0 = automatic (as big as the page allows).")
    tc1 = st.columns([2, 1, 1])
    tfam_ = font_families()
    tcur_ = S("tb_font") or "Helvetica"
    tbv = {"tb_font": tc1[0].selectbox("Table text - font", tfam_, tfam_.index(tcur_) if tcur_ in tfam_ else 0, key="tbf"),
           "tb_size": tc1[1].number_input("Table text - size (pt)", 0.0, 30.0, float(S("tb_size") or 0), 0.5, key="tbs"),
           "tb_color": tc1[2].color_picker("Table text - colour", S("tb_color") or "#000000", key="tbc")}
    tc2 = st.columns([2, 2, 1])
    same_ = ["Same as text"] + tfam_
    for k_, lab_, col_ in (("tn_font", "Money figures - font", tc2[0]), ("th_font", "Heading row - font", tc2[1])):
        cur2_ = S(k_) or "Same as text"
        tbv[k_] = col_.selectbox(lab_, same_, same_.index(cur2_) if cur2_ in same_ else 0, key="x_" + k_)
    tbv["th_scale"] = tc2[2].number_input("Heading size (% of text)", 50, 300, int(float(S("th_scale") or 100)), 5, key="ths")
    cc = st.columns(5)
    hbg = cc[0].color_picker("Header row colour", S("pdf_head_bg"))
    hfg = cc[1].color_picker("Header text colour", S("pdf_head_fg"))
    tbg = cc[2].color_picker("TOTAL row colour", S("pdf_tot_bg"))
    tfg = cc[3].color_picker("TOTAL text colour", S("pdf_tot_fg"))
    prb = cc[4].text_input("Prepared by (name, bottom left)", S("prepared_by"))
    bc = st.columns([1, 1, 4])
    if bc[0].button("💾 Save print look", key="logo_save"):
        new_logo = S("logo_b64")
        if up is not None:
            import base64
            raw_ = up.getvalue()
            try:
                from PIL import Image
                im_ = Image.open(io.BytesIO(raw_))
                im_.thumbnail((700, 400))
                buf_ = io.BytesIO()
                im_.save(buf_, format="PNG")
                raw_ = buf_.getvalue()
            except Exception:
                pass
            new_logo = base64.b64encode(raw_).decode() if len(raw_) < 600000 else ""
            if not new_logo:
                st.error("The logo file is too big - use a smaller picture.")
        for k, v in dict(logo_b64=new_logo, logo_t1=lt1, logo_t2=lt2, logo_t3=lt3, logo_pos=lpos, logo_h=lhh, logo_s1=ls1, logo_s2=ls2, logo_s3=ls3, logo_c1=lc1, logo_c1t=lc1t, logo_c2=lc2, logo_c3=lc3, prepared_by=prb, pdf_head_bg=hbg, pdf_head_fg=hfg,
                         pdf_tot_bg=tbg, pdf_tot_fg=tfg, **hdv, **tbv).items():
            q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)), fetch=False)
        st.session_state["logo_v"] = st.session_state.get("logo_v", 0) + 1      # empty file box again
        st.success("Saved - all new prints use it."); st.rerun()
    if bc[1].button("🗑 Remove logo", key="logo_del"):
        q("INSERT INTO settings(k,v) VALUES('logo_b64','') ON CONFLICT(k) DO UPDATE SET v=''", fetch=False)
        st.session_state["logo_v"] = st.session_state.get("logo_v", 0) + 1
        st.rerun()
    if S("logo_b64"):
        import base64
        st.image(base64.b64decode(S("logo_b64")), width=int(float(S("logo_h") or 40)) * 3, caption="Current logo")
    if role == "Admin" and not _restricted:
        st.divider()
        st.subheader("💾 Backup & Restore")
        _backup_ui()
    if role == "Admin" and not _restricted:
        st.divider()
        st.subheader("User access (which menu each user can open)")
        st.caption("Choose a user and tick the menus he may see in the navigation bar. A user with NO menus ticked uses the "
                   "default of his role. The main user 'admin' always sees everything. Any other user (even with role Admin) can be limited here.")
        if st.session_state.get("ua_flash"):
            st.success(st.session_state.pop("ua_flash"))
        with st.expander("➕ Add a new user (any number of users)"):
            with st.form("ua_new", clear_on_submit=True):
                c = st.columns(3)
                nu, np_, nr = c[0].text_input("Username"), c[1].text_input("Password", type="password"), \
                    c[2].selectbox("Role", ["Manager", "HR", "Admin"])
                if st.form_submit_button("Create user") and nu.strip() and np_:
                    q("INSERT INTO users(username,pw,role) VALUES(?,?,?) ON CONFLICT(username) "
                      "DO UPDATE SET pw=excluded.pw, role=excluded.role", (nu.strip(), pw(np_), nr), fetch=False)
                    st.session_state["ua_flash"] = f"User '{nu.strip()}' saved. Now choose him below and give his menu access."
                    st.rerun()
        us_ = q("SELECT username, role, perms, lock_ok, fin_ok FROM users ORDER BY username")
        us_ = us_[(us_.username != "admin") & (us_.username != st.session_state.user)]
        if us_.empty:
            st.info("No other users yet - add one with 'Add a new user' above.")
        else:
            ua = st.selectbox("User", us_.username.tolist(), key="ua_user")
            cur_p = parse_perms(us_[us_.username == ua].perms.iloc[0])
            ro_ = us_[us_.username == ua].role.iloc[0]
            grid_ = pd.DataFrame({"Menu": ALL,
                                  "Show": [m in cur_p for m in ALL],
                                  "Edit": [(("E" in cur_p[m]) if cur_p.get(m) is not None else ro_ in ("Admin", "HR")) if m in cur_p else False for m in ALL],
                                  "Delete": [(("D" in cur_p[m]) if cur_p.get(m) is not None else ro_ == "Admin") if m in cur_p else False for m in ALL]})
            ed_ = st.data_editor(grid_, hide_index=True, use_container_width=True, disabled=["Menu"], key=f"ua_g_{ua}",
                                 column_config={"Show": st.column_config.CheckboxColumn(help="Menu appears in the navigation bar"),
                                                "Edit": st.column_config.CheckboxColumn(help="Can add / change data on this menu"),
                                                "Delete": st.column_config.CheckboxColumn(help="Can delete data on this menu")})
            ch = ["%s:V%s%s" % (r_.Menu, "E" if r_.Edit else "", "D" if r_.Delete else "")
                  for r_ in ed_.itertuples(index=False) if r_.Show or r_.Edit or r_.Delete]
            oth_ = [x for x in us_.username.tolist() if x != ua]
            cp_ = st.selectbox("Copy access from another user (saves time for many users)", ["—"] + oth_, key=f"ua_cp_{ua}")
            if cp_ != "—" and st.button(f"📋 Copy {cp_}'s access to {ua}", key="ua_copy"):
                q("UPDATE users SET perms=? WHERE username=?",
                  (us_[us_.username == cp_].perms.iloc[0], ua), fetch=False)
                st.session_state["ua_flash"] = f"Copied {cp_}'s access to {ua}."
                st.session_state.pop(f"ua_g_{ua}", None)
                st.rerun()
            lk_ = st.checkbox("🔒 Can lock / unlock the date in the navigation bar (and work on locked dates)", value=bool(us_[us_.username == ua].lock_ok.iloc[0] == 1),
                              key=f"ua_lk_{ua}")
            fk_ = st.checkbox("✅ Can finalize (freeze) the payroll - company / section / month wise", value=bool(us_[us_.username == ua].fin_ok.iloc[0] == 1),
                              key=f"ua_fk_{ua}")
            c = st.columns([1, 1, 4])
            if c[0].button("💾 Save access", key="ua_save"):
                q("UPDATE users SET lock_ok=?, fin_ok=? WHERE username=?", (1 if lk_ else 0, 1 if fk_ else 0, ua), fetch=False)
                q("UPDATE users SET perms=? WHERE username=?", ("|".join(ch), ua), fetch=False)
                st.session_state["ua_flash"] = (f"Saved: {ua} can open {len(ch)} menus." if ch
                                                else f"Saved: {ua} uses the default menus of his role.")
                st.rerun()
            if c[1].button("↺ Role default", key="ua_reset"):
                q("UPDATE users SET perms=NULL WHERE username=?", (ua,), fetch=False)
                st.rerun()
            fmt_ = lambda v: ", ".join(f"{k_}{' [' + ('Edit ' if 'E' in (f_ or '') else '') + ('Delete' if 'D' in (f_ or '') else '') + ']' if f_ and len(f_) > 1 else (' [view]' if f_ else '')}".replace(" ]", "]")
                                       for k_, f_ in parse_perms(v).items()) or "(role default)"
            show = us_.assign(Menus=us_.perms.map(fmt_))
            tbl(show[["username", "role", "Menus"]].rename(columns={"username": "User", "role": "Role"}), False)
    st.divider()
    st.subheader("Special holidays (Eid / special days)")
    st.caption("From the date you give, for the number of days you give. These days are left out of the month's working days "
               "(like Fridays) for the chosen Company / Kofil / Section (All = everyone). Staff who work get all their hours "
               "at the holiday rate per hour; rate 0 = their OT rate.")
    cm_, ds_, sp_ = q("SELECT * FROM companies"), q("SELECT * FROM departments"), q("SELECT * FROM sponsors")
    c = st.columns(4)
    hf = c[0].date_input("From date", today(), key="hol_f")
    hn = c[1].number_input("Number of days", 1, 30, 1, key="hol_n")
    hco = c[2].selectbox("Company", ["All"] + cm_.name.tolist(), key="hol_c")
    hsp = c[3].selectbox("Sponsor / Kofil", ["All"] + sp_.name.tolist(), key="hol_k")
    c = st.columns(4)
    hse = c[0].selectbox("Section", ["All"] + ds_.name.tolist(), key="hol_s")
    hrt = c[1].number_input("Holiday rate per hour (0 = OT rate)", 0.0, key="hol_r")
    hnt = c[2].text_input("Note (e.g. Eid al-Fitr)", key="hol_t")
    if c[3].button("➕ Add special holiday", key="hol_add"):
        idf = lambda t, n: None if n == "All" else int(t[t.name == n].id.iloc[0])
        q("INSERT INTO holidays(from_day,to_day,company_id,dept_id,sponsor_id,rate,note) VALUES(?,?,?,?,?,?,?)",
          (str(hf), str(hf + timedelta(days=int(hn) - 1)), idf(cm_, hco), idf(ds_, hse), idf(sp_, hsp), float(hrt), hnt),
          fetch=False)
        st.session_state["flash"] = "Special holiday added"
        st.rerun()


# =====================================================================================
# EDIT / DELETE  (paste this whole block at the VERY END of hrm_app.py, no indentation)
# =====================================================================================
CAN_EDIT = ("Admin", "HR")      # roles that can edit   (change here if you want)
CAN_DELETE = ("Admin",)         # roles that can delete (change here if you want)


def manage(table, sql, params=(), edit=(), fks=None, selects=None, hide=(), used_in=(), cascade=(), key="m",
           after_upd=None, before_del=None, guard=None, flt=None, cols=None, post=None, check_upd=None, otcol=None, labels=None):
    """Inline Edit + Delete grid for any table. `sql` must return `id` plus the columns to show."""
    can_e, can_d = _CAN_E, _CAN_D
    if not (can_e or can_d):
        return
    if st.session_state.get("flash"):
        st.success(st.session_state.pop("flash"))
    fks, selects, labels = fks or {}, selects or {}, labels or {}
    df = q(sql, params)
    if post is not None and not df.empty:
        df = post(df)
    for c_, m_ in labels.items():            # show words (Active / Deactive) instead of 1 / 0 - turned back when saved
        if c_ in df.columns:
            df[c_] = df[c_].map(lambda v, m_=m_: m_.get(int(v), v) if not pd.isna(v) else v)
    dcols = date_cols(df)
    for c in dcols:
        df[c] = df[c].map(lambda v: dmy(v) if str(v) not in EMPTY else v)

    def isorow(x):   # hooks (leave sync etc.) work with ISO dates
        x = x.copy()
        for c in dcols:
            if c in x.index and str(x[c]) not in EMPTY:
                x[c] = to_iso(x[c]) or x[c]
        return x
    fsig = ""
    if flt:   # Company / Section / Kofil / Labour / Pay type boxes with 'All' inside, same as the report pages
        cos, secs, spns = (q(f"SELECT name FROM {t}").name.tolist() for t in ("companies", "departments", "sponsors"))
        c = cols or st.columns(5)
        with c[0]:
            co = eff(msel("Company", cos, flt + "_co"), cos)
        with c[1]:
            sec = eff(msel("Section", secs, flt + "_sec"), secs)
        with c[2]:
            spn = eff(msel("Sponsor / Kofil", spns, flt + "_spn"), spns)
        with c[3]:
            lt = eff(msel("Labour", ["Company", "Outside"], flt + "_lab"), ["Company", "Outside"])
        with c[4]:
            pt = eff(msel("Pay type", ["Monthly", "Hourly"], flt + "_pay"), ["Monthly", "Hourly"])
        df = apply_f(df, sec, lt, pt, spn, co).reset_index(drop=True)
        fsig = str((co, sec, spn, lt, pt))
    sq_ = search_box("🔎 Search", key + "q")
    if sq_ and not df.empty:
        df = df[df.astype(str).apply(lambda col: col.str.contains(sq_, case=False, regex=False)).any(axis=1)].reset_index(drop=True)
    if df.empty:
        st.info("No records.")
        return
    lk = {c: q(f"SELECT id,name FROM {t}") for c, (_, t) in fks.items()}
    view = df.copy()
    if otcol and otcol in view.columns:      # OT rate shown as words: Auto (0) / No OT (-1) / the number
        view[otcol] = view[otcol].map(lambda v: "No OT" if pd.isna(v) or float(v) <= 0 else f"{float(v):g}")
    for c in fks:
        view[c] = view[c].fillna("")
    view.insert(0, "S/L", range(1, len(view) + 1))
    all_del = False
    if can_d:
        all_del = st.checkbox("☑ Select all rows for Delete (only the rows shown below)", key=f"{key}da{st.session_state.get(key + 'v', 0)}")
        view.insert(1, "Delete", all_del)
    cfg = {"id": None, **{h: None for h in hide}}
    for c, t in lk.items():
        cfg[c] = st.column_config.SelectboxColumn(options=[""] + t.name.tolist())
    for c, o in selects.items():
        cfg[c] = st.column_config.SelectboxColumn(options=[labels[c][v] for v in o] if c in labels else o)
    editable = (list(edit) + list(fks)) if can_e else []
    if can_d:
        editable.append("Delete")
    ver = st.session_state.get(key + "v", 0)
    ed = st.data_editor(view, hide_index=True, use_container_width=True, column_config=cfg,
                        disabled=[c for c in view.columns if c not in editable], key=f"{key}{ver}{sq_}{fsig}{all_del}")
    _n = [c for c in ed.columns if c not in ("S/L", "id", "emp_id", "Delete", "active") and pd.api.types.is_numeric_dtype(ed[c])
          and not pd.api.types.is_bool_dtype(ed[c]) and "rate" not in c.lower()]
    if _n:
        tbl(pd.DataFrame([{"TOTAL": f"TOTAL ({len(ed)} rows)", **{c: round(float(ed[c].sum()), 2) for c in _n}}]), False)

    def done(msg):
        st.session_state[key + "v"] = ver + 1
        st.session_state["flash"] = msg
        st.rerun()

    if can_e and st.button("💾 Save changes", key=key + "s"):
        if check_upd:                       # validate ALL edited rows first, save nothing if one is wrong
            errs_ = [m_ for i_, r_ in ed.iterrows() for m_ in [check_upd(r_, view.loc[i_])] if m_]
            if errs_:
                for m_ in errs_:
                    st.error("🚫 " + m_)
                return
        n = 0
        for i, r in ed.iterrows():
            o, sets = view.loc[i], {}
            for c in list(edit) + list(fks):
                a, b = r[c], o[c]
                if (pd.isna(a) and pd.isna(b)) or a == b:
                    continue
                if c in fks:
                    t = lk[c]
                    m = t[t.name == a].id
                    sets[fks[c][0]] = int(m.iloc[0]) if len(m) else None
                else:
                    val = None if pd.isna(a) else (a.item() if hasattr(a, "item") else a)
                    if c in labels and val is not None:
                        val = next((k_ for k_, w_ in labels[c].items() if w_ == val), val)
                    if c == otcol:
                        t_ = str(val or "").strip().lower()
                        if t_ in ("", "auto", "0", "no ot", "no", "-1", "none"):
                            val = 0.0
                        else:
                            try:
                                val = float(t_)
                            except ValueError:
                                st.error(f"Row {int(r['id'])}: OT rate must be a number or 'No OT'")
                                return
                            val = max(val, 0.0)
                    if c in dcols and val not in (None, ""):
                        iso = to_iso(val)
                        if iso is None:
                            st.error(f"Row {int(r['id'])}: '{val}' is not a date - write it as DD/MM/YYYY")
                            return
                        val = iso
                    sets[c] = val
            if sets:
                try:
                    q(f"UPDATE {table} SET " + ",".join(f'"{k}"=?' for k in sets) + " WHERE id=?",
                      (*sets.values(), int(r["id"])), fetch=False)
                    if after_upd:
                        after_upd(isorow(o), isorow(r))
                    n += 1
                except Exception as ex:
                    st.error(f"Row {int(r['id'])}: {ex}")
                    return
        done(f"{n} row(s) updated")

    if can_d:
        sel = ed[ed["Delete"] == True]  # noqa: E712
        if len(sel):
            ok = st.checkbox(f"Yes, permanently delete {len(sel)} selected row(s)"
                             + (" together with their attendance, leave, adjustments and costs" if cascade else ""),
                             key=key + "ck")
            if st.button("🗑 Delete ticked rows", key=key + "d"):
                if not ok:
                    st.warning("Tick the confirm box first.")
                else:
                    errs, n = [], 0
                    for _, r in sel.iterrows():
                        i = int(r["id"])
                        msg = guard(r) if guard else None
                        busy = [t for t, c in used_in if q(f"SELECT COUNT(*) AS n FROM {t} WHERE {c}=?", (i,)).n[0]]
                        if msg or busy:
                            errs.append(msg or f"id {i} is still used in '{busy[0]}' - reassign it first")
                            continue
                        if before_del:
                            before_del(isorow(r))
                        for t, c in cascade:
                            q(f"DELETE FROM {t} WHERE {c}=?", (i,), fetch=False)
                        if table == "employees":     # the frozen payroll rows (and their history) of a deleted worker go too
                            for t_ in ("payroll_final2", "payroll_final_hist"):
                                q(f"DELETE FROM {t_} WHERE code=?", (str(r.get("code") or ""),), fetch=False)
                        q(f"DELETE FROM {table} WHERE id=?", (i,), fetch=False)
                        n += 1
                    if n:
                        done(f"{n} row(s) deleted" + (" | skipped: " + " | ".join(errs) if errs else ""))
                    else:
                        st.error(" | ".join(errs))


def dr(key, cols=None):
    c = cols or st.columns(2)
    return str(dbox(c[0], "From", today().replace(day=1), key + "1")), str(dbox(c[1], "To", today(), key + "2"))


def lv_clear(r):  # remove the attendance rows an approved leave created
    if r["status"] == "Approved":
        q("DELETE FROM attendance WHERE emp_id=? AND status IN ('Leave','Absent') AND day BETWEEN ? AND ?",
          (int(r["emp_id"]), r["start"], r["end"]), fetch=False)


def lv_sync(o, r):  # after editing a leave: recalc days and rebuild its attendance rows
    s0, e0 = pd.to_datetime(r["start"]), pd.to_datetime(r["end"])
    days = int((e0 - s0).days + 1)
    q("UPDATE leaves SET days=? WHERE id=?", (days, int(r["id"])), fetch=False)
    if r["status"] == "Approved":
        lv_clear(o)
        for k in range(days):
            q("INSERT INTO attendance(emp_id,day,status,hours) VALUES(?,?,?,0) ON CONFLICT(emp_id,day) "
              "DO UPDATE SET status=excluded.status",
              (int(r["emp_id"]), str(s0.date() + timedelta(k)), "Absent" if r["ltype"] == "Unpaid" else "Leave"),
              fetch=False)


def att_post(df):   # extra display columns for the attendance records grid
    df["total_hrs"] = df.hours.fillna(0) + df.ot_hours.fillna(0)
    df["ot_rate"] = [ot_rate_of(r["_rate"], r.pay_type, r["_otr"] or 0, r.day, r["_join"]) for _, r in df.iterrows()]
    return df.drop(columns=["_rate", "_otr", "_join"])


if (_CAN_E or _CAN_D) and page in ("Commission", "Settings", "Employees", "Transfer", "Setup", "Attendance", "Leave", "Adjustments", "Costs", "Users"):
    st.divider()
    st.subheader("✏️ Edit / 🗑 Delete")
    st.caption("Choose Company / Section / Kofil (or All), change cells, then press Save. To delete: tick 'Delete', "
               "confirm, press Delete. Dates are YYYY-MM-DD.")
    EJ = (" LEFT JOIN companies c ON c.id=e.company_id LEFT JOIN departments d ON d.id=e.dept_id"
          " LEFT JOIN sponsors s ON s.id=e.sponsor_id ")
    EC = "c.name AS company, d.name AS section, s.name AS sponsor, e.labour_type, e.pay_type"

    if page == "Employees":
        manage("employees", """SELECT e.id, e.code, e.name, c.name AS company, d.name AS section, s.name AS sponsor,
            e.labour_type, e.pay_type, e.pay_mode, e.bank_amount, e.rate, e.food_allow, e.special_allow, e.other_allow, e.ot_rate, e.bill_rate, e.nationality,
            e.id_no, e.passport_no, e.phone, e.join_date, e.id_expiry, e.active FROM employees e""" + EJ + "ORDER BY e.code",
               edit=["code", "name", "labour_type", "pay_type", "pay_mode", "bank_amount", "rate", "food_allow", "special_allow", "other_allow", "ot_rate", "bill_rate",
                     "nationality", "id_no", "passport_no", "phone", "join_date", "id_expiry", "active"],
               fks={"company": ("company_id", "companies"), "section": ("dept_id", "departments"),
                    "sponsor": ("sponsor_id", "sponsors")},
               selects={"labour_type": ["Company", "Outside"], "pay_type": ["Monthly", "Hourly"],
                        "pay_mode": ["Bank", "Cash", "Both"], "active": [1, 0]}, labels={"active": {1: "Active", 0: "Deactive"}},
               cascade=[("attendance", "emp_id"), ("leaves", "emp_id"), ("adjustments", "emp_id"), ("costs", "emp_id"), ("transfers", "emp_id"), ("emp_rates", "emp_id"), ("emp_rate_hist", "emp_id")],
               key="emp", flt="xemp", otcol="ot_rate",
               check_upd=lambda r, o: next(iter(emp_conflicts(
                   r["code"] if r["code"] != o["code"] else "", r["id_no"] if r["id_no"] != o["id_no"] else "",
                   r["passport_no"] if r["passport_no"] != o["passport_no"] else "", skip_id=int(r["id"]))), None))

    elif page == "Setup":
        t1, t2, t3, t4, t5 = st.tabs(["Companies", "Sections", "Sponsors / Kofil", "Section bonus", "Extra-hour rules"])
        with t1:
            manage("companies", "SELECT id, name, vat, cycle_day, COALESCE(cycle_month,'Start') AS cycle_month, exh_mode, exh_hours, COALESCE(ot_paid,'Yes') AS ot_paid, "
                   "COALESCE(food_paid,'Yes') AS food_paid, COALESCE(bonus_paid,'Yes') AS bonus_paid, COALESCE(need_card,'No') AS need_card FROM companies ORDER BY name",
                   edit=["name", "vat", "cycle_day", "cycle_month", "exh_mode", "exh_hours", "ot_paid", "food_paid", "bonus_paid", "need_card"],
                   selects={"exh_mode": ["Off", "Instead of OT", "Plus OT"], "cycle_month": ["Start", "Closing"], "ot_paid": ["Yes", "No"],
                            "food_paid": ["Yes", "No"], "bonus_paid": ["Yes", "No"], "need_card": ["No", "Yes"]},
                   used_in=[("employees", "company_id"), ("attendance", "company_id"), ("costs", "company_id"), ("transfers", "from_company"), ("transfers", "to_company")], key="mco")
        with t2:
            manage("departments", "SELECT id, name FROM departments ORDER BY name", edit=["name"],
                   used_in=[("employees", "dept_id"), ("attendance", "dept_id"), ("transfers", "from_dept"), ("transfers", "to_dept")], key="mse")
        with t3:
            manage("sponsors", "SELECT id, name, phone, approved_by FROM sponsors ORDER BY name", edit=["name", "phone", "approved_by"],
                   used_in=[("employees", "sponsor_id"), ("attendance", "sponsor_id"), ("transfers", "from_sponsor"), ("transfers", "to_sponsor")], key="msp")

        with t4:
            manage("heavy_allow", """SELECT h.id, c.name AS company, d.name AS section, COALESCE(h.mode,'Amount') AS mode, h.amount FROM heavy_allow h
                   LEFT JOIN companies c ON c.id=h.company_id LEFT JOIN departments d ON d.id=h.dept_id ORDER BY c.name, d.name""",
                   edit=["mode", "amount"], selects={"mode": ["Amount", "No bonus"]}, fks={"company": ("company_id", "companies"), "section": ("dept_id", "departments")}, key="mhv")
        with t5:
            manage("exh_rules", """SELECT x.id, c.name AS company, d.name AS section, x.mode, x.hours FROM exh_rules x
                   LEFT JOIN companies c ON c.id=x.company_id LEFT JOIN departments d ON d.id=x.dept_id ORDER BY c.name, d.name""",
                   edit=["mode", "hours"], fks={"company": ("company_id", "companies"), "section": ("dept_id", "departments")},
                   selects={"mode": ["Off", "Instead of OT", "Plus OT"]}, key="mexr")

    elif page == "Attendance":
        cc = st.columns(7)
        a1, a2 = dr("mat", cc[:2])
        manage("attendance", """SELECT a.id, a.day, e.code, e.name AS employee, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no,
            e.pay_type, c.name AS company, d.name AS section, s.name AS sponsor, e.labour_type, a.status, a.hours, a.ot_hours,
            e.rate AS _rate, e.ot_rate AS _otr, e.join_date AS _join FROM attendance a
            JOIN employees e ON e.id=a.emp_id LEFT JOIN companies c ON c.id=COALESCE(a.company_id,e.company_id)
            LEFT JOIN departments d ON d.id=COALESCE(a.dept_id,e.dept_id) LEFT JOIN sponsors s ON s.id=COALESCE(a.sponsor_id,e.sponsor_id)
            WHERE a.day BETWEEN ? AND ? ORDER BY a.day DESC, e.code""", (a1, a2),
               edit=["status", "hours", "ot_hours"], selects={"status": ["Present", "Absent", "Leave", "Return", "Off"]},
               key="att", flt="xatt", cols=cc[2:], post=att_post)

    elif page == "Leave":
        cc = st.columns(7)
        a1, a2 = dr("mlv", cc[:2])
        manage("leaves", "SELECT l.id, l.emp_id, e.code, e.name AS employee, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no, " + EC + ", l.ltype, l.start, l.\"end\", l.days, "
               "l.status FROM leaves l JOIN employees e ON e.id=l.emp_id" + EJ +
               "WHERE l.start<=? AND l.\"end\">=? ORDER BY l.start DESC", (a2, a1),
               edit=["ltype", "start", "end"], hide=("emp_id",),
               selects={"ltype": ["Annual", "Sick", "Emergency", "Unpaid", "Other"]},
               after_upd=lv_sync, before_del=lv_clear, key="lv", flt="xlv", cols=cc[2:])

    elif page == "Adjustments":
        cc = st.columns(7)
        a1, a2 = dr("mad", cc[:2])
        manage("adjustments", "SELECT a.id, a.day, e.code, e.name AS employee, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no, " + EC + ", a.kind, a.amount, a.note "
               "FROM adjustments a JOIN employees e ON e.id=a.emp_id" + EJ +
               "WHERE a.day BETWEEN ? AND ? ORDER BY a.day DESC", (a1, a2),
               edit=["day", "kind", "amount", "note"],
               selects={"kind": ["Advance", "Deduction", "Bonus", "Allowance", "Supervisor/Operator", "Foundation Day",
                                 "Skill/Villa", "Extra", "Eid Bonus"]}, key="adj", flt="xadj", cols=cc[2:])

    elif page == "Costs":
        cc = st.columns(7)
        a1, a2 = dr("mco", cc[:2])
        manage("costs", """SELECT x.id, x.day, x.category, e.code, COALESCE(e.id_no,'') AS iqama_id, COALESCE(e.passport_no,'') AS passport_no, c.name AS company, d.name AS section, s.name AS sponsor,
            e.labour_type, e.pay_type, x.amount, x.note FROM costs x LEFT JOIN employees e ON e.id=x.emp_id
            LEFT JOIN companies c ON c.id=x.company_id LEFT JOIN departments d ON d.id=e.dept_id
            LEFT JOIN sponsors s ON s.id=e.sponsor_id WHERE x.day BETWEEN ? AND ? ORDER BY x.day DESC""", (a1, a2),
               edit=["day", "category", "amount", "note"], fks={"company": ("company_id", "companies")},
               selects={"category": ["ID / Iqama (Juazat)", "Work permit", "Insurance", "Transfer", "Muqeem / Monduf fee",
                                     "Exit re-entry", "Passport", "Medical", "Vacation ticket", "GOSI", "Other"]},
               key="cst", flt="xcost", cols=cc[2:])

    elif page == "Commission":
        manage("commissions", """SELECT k.id, k.person, k.phone, c.name AS company, d.name AS section, s.name AS sponsor, k.rate, k.note, k.active
            FROM commissions k LEFT JOIN companies c ON c.id=k.company_id LEFT JOIN departments d ON d.id=k.dept_id
            LEFT JOIN sponsors s ON s.id=k.sponsor_id ORDER BY k.person""", edit=["person", "phone", "rate", "note", "active"],
               fks={"company": ("company_id", "companies"), "section": ("dept_id", "departments"),
                    "sponsor": ("sponsor_id", "sponsors")}, selects={"active": [1, 0]}, labels={"active": {1: "Active", 0: "Deactive"}}, key="com")
        st.caption("Active 1 = counted in the report, 0 = paused. Empty Company / Section / Kofil = no limit.")

    elif page == "Settings":
        manage("holidays", """SELECT h.id, h.from_day, h.to_day, c.name AS company, d.name AS section, s.name AS sponsor,
            h.rate, h.note FROM holidays h LEFT JOIN companies c ON c.id=h.company_id
            LEFT JOIN departments d ON d.id=h.dept_id LEFT JOIN sponsors s ON s.id=h.sponsor_id ORDER BY h.from_day DESC""",
               edit=["from_day", "to_day", "rate", "note"],
               fks={"company": ("company_id", "companies"), "section": ("dept_id", "departments"),
                    "sponsor": ("sponsor_id", "sponsors")}, key="hol")
        st.caption("Empty Company / Section / Kofil = applies to everyone. Dates are YYYY-MM-DD.")

    elif page == "Transfer":
        cc = st.columns(7)
        a1, a2 = dr("mtr", cc[:2])
        manage("transfers", TRF_SQL, (a1, a2), edit=["day", "note"], key="trn", flt="xtrf", cols=cc[2:])
        st.caption("Deleting a history line does not move the employee back - make a new transfer for that.")

    elif page == "Users":
        manage("users", "SELECT id, username, role FROM users ORDER BY username", edit=["username", "role"],
               selects={"role": ["Admin", "HR", "Manager"]},
               guard=lambda r: "You cannot delete the user you are logged in as"
               if r["username"] == st.session_state.user else None, key="usr")
