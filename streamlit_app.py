
import sqlite3, os
from pathlib import Path
from datetime import date
import pandas as pd
import streamlit as st
from werkzeug.security import generate_password_hash, check_password_hash

DB = Path(os.environ.get("DATABASE_PATH", str(Path(__file__).parent / "progresstrack.db")))
TEMP = "123123"
USERS = [
("letumandombe@gmail.com","member"),("nnehenglihaelo08@gmail.com","member"),
("mathopetsepo6@gmail.com","member"),("molupetsepo254@gmail.com","member"),
("letumamazama@gmail.com","member"),("letsekashabe@gmail.com","member"),
("nkebepeter17@gmail.com","member"),("bohlokoacharles88@gmail.com","member"),
("moabitech@gmail.com","admin")]

st.set_page_config(page_title="ProgressTrack", page_icon="📊", layout="wide")

def conn():
    c=sqlite3.connect(DB, check_same_thread=False); c.row_factory=sqlite3.Row; return c
def run(sql,args=()):
    with conn() as c: c.execute(sql,args); c.commit()
def df(sql,args=()):
    with conn() as c: return pd.read_sql_query(sql,c,params=args)
def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE COLLATE NOCASE,
        password_hash TEXT,role TEXT,must_change INTEGER DEFAULT 1,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY,item TEXT,qty INTEGER,cost REAL,price REAL,
        sold_on TEXT,notes TEXT,by_email TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS discussions(id INTEGER PRIMARY KEY,subject TEXT,message TEXT,
        by_email TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        if c.execute("SELECT COUNT(*) FROM users").fetchone()[0]==0:
            for email,role in USERS:
                c.execute("INSERT INTO users(email,password_hash,role,must_change) VALUES(?,?,?,1)",
                          (email,generate_password_hash(TEMP),role))
def login():
    st.title("📊 ProgressTrack")
    st.subheader("Business progress and sales tracking")
    with st.form("login"):
        email=st.text_input("Email").strip().lower()
        pw=st.text_input("Password",type="password")
        ok=st.form_submit_button("Sign in",use_container_width=True)
    if ok:
        with conn() as c: u=c.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        if u and check_password_hash(u["password_hash"],pw):
            st.session_state.user=dict(id=u["id"],email=u["email"],role=u["role"],must_change=u["must_change"])
            st.rerun()
        else: st.error("Email or password is incorrect.")
    st.info("Temporary password for initial accounts: 123123. You must change it after signing in.")
def change_pw(u):
    st.title("Change your temporary password")
    with st.form("change_pw"):
        a=st.text_input("New password (at least 8 characters)",type="password")
        b=st.text_input("Confirm password",type="password")
        ok=st.form_submit_button("Save password")
    if ok:
        if len(a)<8: st.error("Use at least 8 characters.")
        elif a!=b: st.error("Passwords do not match.")
        else:
            run("UPDATE users SET password_hash=?,must_change=0 WHERE id=?",(generate_password_hash(a),u["id"]))
            st.session_state.user["must_change"]=0; st.success("Password changed."); st.rerun()
def dashboard():
    st.title("Business dashboard")
    day=st.date_input("Review date",date.today()).isoformat()
    x=df("""SELECT COALESCE(SUM(qty),0) units,COALESCE(SUM(qty*price),0) revenue,
    COALESCE(SUM(qty*cost),0) costs,COALESCE(SUM(qty*(price-cost)),0) profit FROM sales WHERE sold_on=?""",(day,)).iloc[0]
    a,b,c,d=st.columns(4)
    a.metric("Items sold",int(x.units)); b.metric("Revenue",f"M {x.revenue:,.2f}")
    c.metric("Product costs",f"M {x.costs:,.2f}"); d.metric("Estimated gross profit",f"M {x.profit:,.2f}")
    st.caption("Gross profit = (unit selling price − unit cost) × quantity. It excludes overhead expenses.")
    best=df("SELECT item Item,SUM(qty) Units,SUM(qty*price) Revenue FROM sales WHERE sold_on=? GROUP BY item ORDER BY Units DESC",(day,))
    st.subheader("Top items sold")
    if best.empty: st.info("No sales for this date.")
    else: st.dataframe(best,use_container_width=True,hide_index=True); st.bar_chart(best.set_index("Item")["Units"])
    st.subheader("Recent sales")
    st.dataframe(df("SELECT sold_on Date,item Item,qty Quantity,price [Unit price],by_email [Recorded by] FROM sales ORDER BY id DESC LIMIT 10"),use_container_width=True,hide_index=True)
def sales_page(u):
    st.title("Sales records")
    with st.form("sale"):
        a,b=st.columns(2); item=a.text_input("Item / product name"); qty=b.number_input("Quantity",1,step=1)
        c,d=st.columns(2); cost=c.number_input("Unit cost (M)",0.0,step=.5); price=d.number_input("Selling price (M)",0.0,step=.5)
        sold=st.date_input("Date sold",date.today()); notes=st.text_input("Notes (optional)")
        ok=st.form_submit_button("Save sale",use_container_width=True)
    if ok:
        if not item.strip(): st.error("Enter an item name.")
        else:
            run("INSERT INTO sales(item,qty,cost,price,sold_on,notes,by_email) VALUES(?,?,?,?,?,?,?)",
                (item.strip(),qty,cost,price,sold.isoformat(),notes,u["email"]))
            st.success("Sale saved."); st.rerun()
    records=df("SELECT id,sold_on Date,item Item,qty Quantity,cost [Unit cost],price [Selling price],qty*(price-cost) [Gross profit],by_email [Recorded by] FROM sales ORDER BY sold_on DESC,id DESC")
    st.subheader("All sales")
    if records.empty: st.info("No sales records yet."); return
    st.dataframe(records.drop(columns=["id"]),use_container_width=True,hide_index=True)
    opts=records.to_dict("records")
    labels={r["id"]:f'#{r["id"]} · {r["Date"]} · {r["Item"]} · {r["Recorded by"]}' for r in opts}
    sid=st.selectbox("Select record to delete",list(labels),format_func=lambda x:labels[x])
    owner=next(r["Recorded by"] for r in opts if r["id"]==sid)
    allowed=u["role"]=="admin" or owner.lower()==u["email"].lower()
    if st.button("Delete selected sale",disabled=not allowed):
        run("DELETE FROM sales WHERE id=?",(sid,)); st.success("Deleted."); st.rerun()
    if not allowed: st.caption("Members can delete only their own records.")
def reports():
    st.title("Sales reports")
    a,b=st.columns(2); start=a.date_input("From",date.today().replace(day=1)); end=b.date_input("To",date.today())
    if start>end: st.error("From date must not be after To date."); return
    r=df("""SELECT sold_on Date,SUM(qty) [Items sold],SUM(qty*price) Revenue,
    SUM(qty*cost) Costs,SUM(qty*(price-cost)) [Gross profit] FROM sales
    WHERE sold_on BETWEEN ? AND ? GROUP BY sold_on ORDER BY sold_on DESC""",(start.isoformat(),end.isoformat()))
    if r.empty: st.info("No records in this date range.")
    else:
        a,b,c=st.columns(3); a.metric("Revenue",f"M {r.Revenue.sum():,.2f}"); b.metric("Costs",f"M {r.Costs.sum():,.2f}"); c.metric("Gross profit",f"M {r['Gross profit'].sum():,.2f}")
        st.dataframe(r,use_container_width=True,hide_index=True)
        st.line_chart(r.sort_values("Date").set_index("Date")[["Revenue","Gross profit"]])
        st.download_button("Download CSV",r.to_csv(index=False).encode(), "sales_report.csv","text/csv")
def discussions(u):
    st.title("Suggestions and improvements")
    with st.form("discussion"):
        subject=st.text_input("Subject"); message=st.text_area("Suggestion / discussion")
        ok=st.form_submit_button("Post suggestion")
    if ok:
        if subject.strip() and message.strip():
            run("INSERT INTO discussions(subject,message,by_email) VALUES(?,?,?)",(subject,message,u["email"])); st.success("Posted."); st.rerun()
        else: st.error("Enter a subject and message.")
    posts=df("SELECT subject Subject,message Message,by_email Author,created_at Posted FROM discussions ORDER BY id DESC")
    for _,p in posts.iterrows():
        with st.container(border=True):
            st.markdown("**"+p.Subject+"**"); st.caption(f"{p.Author} · {p.Posted}"); st.write(p.Message)
    if posts.empty: st.info("No suggestions yet.")
def members(u):
    st.title("Member administration")
    with st.form("add_user"):
        email=st.text_input("New email address").strip().lower()
        role=st.selectbox("Role",["member","admin"])
        ok=st.form_submit_button("Add account")
    if ok:
        if "@" not in email: st.error("Enter a valid email.")
        else:
            try:
                run("INSERT INTO users(email,password_hash,role,must_change) VALUES(?,?,?,1)",(email,generate_password_hash(TEMP),role))
                st.success(f"Added {email}. Temporary password: 123123."); st.rerun()
            except sqlite3.IntegrityError: st.error("That account already exists.")
    people=df("SELECT id,email,role,created_at FROM users ORDER BY role DESC,email")
    st.subheader("Registered accounts"); st.dataframe(people.drop(columns=["id"]),use_container_width=True,hide_index=True)
    others=people[people.id!=u["id"]]
    if not others.empty:
        choices={int(r.id):f"{r.email} ({r.role})" for _,r in others.iterrows()}
        uid=st.selectbox("Select account to delete",list(choices),format_func=lambda x:choices[x])
        if st.button("Delete selected account"):
            run("DELETE FROM users WHERE id=?",(uid,)); st.success("Account deleted; historical records remain."); st.rerun()
    st.caption("You cannot delete the administrator account currently signed in.")
def main():
    init()
    if "user" not in st.session_state: login(); return
    u=st.session_state.user
    if u["must_change"]: change_pw(u); return
    with st.sidebar:
        st.title("📊 ProgressTrack"); st.caption(u["email"]); st.write("Role: **"+u["role"].title()+"**")
        pages=["Dashboard","Sales","Reports","Suggestions"]+ (["Members"] if u["role"]=="admin" else [])
        page=st.radio("Menu",pages)
        if st.button("Log out",use_container_width=True): del st.session_state.user; st.rerun()
    {"Dashboard":dashboard,"Sales":lambda:sales_page(u),"Reports":reports,"Suggestions":lambda:discussions(u),"Members":lambda:members(u)}[page]()
main()
