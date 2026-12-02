from flask import Flask,request,render_template,redirect,url_for,flash,session,send_file
from flask_session import Session #secure session layer
from stoken import endata,dndata
from otp import genotp
from cmail import send_mail
from datetime import datetime,timedelta
import mysql.connector #mysql connector module for mysql integration
from mysql.connector import (connection)
from io import BytesIO
import re
import os
import mysql.connector
import flask_excel as excel
db_host = os.getenv("DB_HOST", "localhost")

db_port = int(
    os.getenv("DB_PORT", "4000" if db_host != "localhost" else "3306")
)

db_config = {
    "host": db_host,
    "port": db_port,
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": "snmp037"
}

if db_host != "localhost":
    db_config.update({
        "ssl_ca": os.path.join(os.path.dirname(__file__), "ca.pem"),
        "ssl_verify_cert": True,
        "ssl_verify_identity": True
    })

app = Flask(__name__)

app.config["SESSION_TYPE"] = "filesystem"

app.config["SESSION_FILE_DIR"] = (
    "/tmp/flask_session" if os.getenv("VERCEL") else "flask_session"
)

app.config["SESSION_PERMANENT"] = False

Session(app)
excel.init_excel(app) #initialization of excel module
app.config['SESSION_TYPE']='filesystem' #configuration to store session data in filesystem
app.secret_key='code@345'
 #integration of session
@app.route('/',methods=['GET'])
def home():
    return render_template('welcome.html')
@app.route('/register',methods=['GET','POST'])
def register():
    if request.method=='POST':
        print(request.form)
        username=request.form['username']
        useremail=request.form['useremail']
        user_password=request.form['userpassword']
        server_otp=genotp() #returns otp
        subject='User otp verification For SNM project'
        body=f'use the given otp {server_otp}'
        send_mail(to=useremail,subject=subject,body=body)
        otp_expiry_time=datetime.now()+timedelta(minutes=5)
        mydb.ping(reconnect=True) #automatically reconnect mysql connection
        cursor=mydb.cursor() #cursor object to communicate with mysql
        cursor.execute('select userid,account_status from user where useremail=%s',[useremail])
        stored_details=cursor.fetchone() #(1,'inactive') ()
        if stored_details:
            if stored_details[1]=='active':
                return 'login'
            if stored_details[1]=='inactive':
                cursor.execute('update user set otp=%s,otp_expiry_time=%s,account_status=%s where useremail=%s',[server_otp,otp_expiry_time,'inactive',useremail])
        else:
            cursor.execute('insert into user(username,useremail,userpassword,otp,otp_expiry_time,account_status) values(%s,%s,%s,%s,%s,%s)',[username,useremail,user_password,server_otp,otp_expiry_time,'inactive'])
        mydb.commit()
        flash('OTP has been sent to given mail')
        return redirect(url_for('otp_verify',useremail=useremail))
    return render_template('register.html')
@app.route('/otp_verify/<useremail>',methods=['GET','POST'])
def otp_verify(useremail):
    if request.method=='POST':
        userotp=request.form['userotp']
        user_otp_time=datetime.now() #12:16:00
        #get stored otp in DB
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select userid,account_status,otp,otp_expiry_time from user where useremail=%s',[useremail])
        user_data=cursor.fetchone() #(1,'inactive','T7vD5g','2026-11-02 11:59:16')
        if not user_data:
            flash('User not found')
            return redirect(url_for('otp_verify',useremail=useremail))
        if user_data[1]=='active':
            flash('User already existed ')
            return 'login'
        if user_data[1]=='inactive' and user_data[3]<user_otp_time:
            flash('OTP expired register again')
            return redirect(url_for('register'))
        if user_data[1]=='inactive' and user_data[3]>user_otp_time:
            if user_data[2]==userotp:
                cursor.execute('update user set otp=null ,otp_expiry_time=null,account_status=%s where useremail=%s',['active',useremail])
                mydb.commit()
                flash('OTP verified successfully')
                return ' otp verified login'
            else:
                flash('OTP invalid')
                return redirect(url_for('otp_verify',useremail=useremail)) 
    return render_template('otpverify.html')
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        login_email=request.form['Email']
        login_password=request.form['Password']
        #check weather email registered or not
        #user actived 
        #password validation
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select userid,account_status,userpassword from user where useremail=%s',[login_email])
        user_data=cursor.fetchone()
        if not user_data:
            flash('User not existed pls register first')
            return redirect(url_for('login'))
        if user_data[1]=='inactive':
            flash('pls register again and verify otp')
            return redirect(url_for('login'))
        if user_data[1]=='active':
            if user_data[2]==login_password:
                print(session,'Before creation')
                #creating session for future user Authecation access
                session['user']=login_email
                print(session,'After creation')
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid password')
                return redirect(url_for('login'))
        else:
            flash('something went worng ')
    return render_template('login.html')
@app.route('/dashboard',methods=['GET'])
def dashboard():
    if 'user' not in session:
        flash('pls login to access dashboard')
        return redirect(url_for('login'))
    return render_template('dashboard.html')
@app.route('/notes/add',methods=['GET','POST'])
def addnotes():
    if 'user' not in session:
        flash('pls login to add notes')
        return redirect(url_for('login'))
    try:
        if request.method=='POST':
            title=request.form['title'].strip()
            if not title:
                flash('Notes title required')
                return redirect(url_for('addnotes'))
            desc=request.form['description']
            mydb.ping(reconnect=True)
            cursor=mydb.cursor(buffered=True)
            cursor.execute('insert into Notes(title,description,userid) values(%s,%s,(select userid from user where useremail=%s))',[title,desc,session.get('user')])
            mydb.commit()
            flash('Notes added successfully')
            return redirect(url_for('addnotes'))
        return render_template('addnotes.html')
    except Exception as e:
        print(str(e))
        flash('Could not add notes')
        return redirect(url_for('dashboard'))
    
@app.route('/logout',methods=['POST'])
def logout():
    if 'user' not in session:
        flash('pls login to logout')
        return redirect(url_for('login'))
    session.clear()
    return redirect(url_for('login'))


@app.route('/notes')
def view_notes():

    if 'user' not in session:
        flash('Please login to logout')
        return redirect(url_for('login'))
    cursor=None
    try:
        user_email = session.get('user')
        mydb.ping(reconnect=True)
        cursor = mydb.cursor(buffered=True)
        cursor.execute('select * from Notes where userid=(select userid from user where useremail=%s)', [user_email])
        notes_data=cursor.fetchall() #[(1,'python','pydesc',1,'2026-11-02'),(2,'java','javad',1,'2026-11-02')]
        return render_template('viewallnotes.html', notes_data=notes_data)
    except Exception as e:
        print(str(e))
        flash('Could not fetch notes')
        return redirect(url_for('dashboard'))
    finally:
        if cursor:
            cursor.close()

    
@app.route('/notes/<nid>',methods=['GET'])
def viewnotes(nid):

    if 'user' not in session:
        flash('Please login to logout')
        return redirect(url_for('login'))
    cursor=None
    try:
        user_email = session.get('user')
        mydb.ping(reconnect=True)
        cursor = mydb.cursor(buffered=True)
        cursor.execute('select * from Notes where userid=(select userid from user where useremail=%s)and notesid=%s', [user_email,nid])
        notes_data=cursor.fetchone() #[(1,'python','pydesc',1,'2026-11-02'),(2,'java','javad',1,'2026-11-02')]
        return render_template('viewnotes.html', notes_data=notes_data)
    except Exception as e:
        print(e)
        flash('Could not fetch notes details')
        return redirect(url_for('dashboard'))
    finally:
        if cursor:
            cursor.close()


@app.route('/delete/notes/<int:nid>', methods=['GET'])
def deletenotes(nid):
    if 'user' not in session:
        flash('Please login to delete notes')
        return redirect(url_for('login'))
    cursor = None
    try:
        user_email = session.get('user')
        mydb.ping(reconnect=True)
        cursor = mydb.cursor(buffered=True)
        cursor.execute(
            '''
            DELETE FROM notes
            WHERE userid = (
                SELECT userid FROM user
                WHERE useremail = %s
            )
            AND notesid = %s
            ''',
            (user_email, nid)
        )
        deleted_count = cursor.rowcount
        mydb.commit()
        if deleted_count > 0:
            flash('Note deleted successfully')
        else:
            flash('Note not found')
        return redirect('/notes')
    except Exception as e:
        mydb.rollback()
        print(e)
        flash('Could not delete note')
        return redirect('/notes')
    finally:
        if cursor:
            cursor.close()

@app.route('/notes/update/<nid>',methods=['GET','POST'])
def updatenotes(nid):
    if 'user' not in session:
        flash('pls login first')
        return redirect(url_for('login'))
    try:
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from Notes where notesid=%s and userid=(select userid from user where useremail=%s)',[nid,session.get('user')])
        notes_data=cursor.fetchone()
        if request.method=='POST':
            updated_title=request.form['title']
            updated_desc=request.form['description']
            cursor.execute('update Notes set title=%s,description=%s where notesid=%s and userid=(select userid from user where useremail=%s)',[updated_title,updated_desc,nid,session.get('user')])
            mydb.commit()
            flash('NOtes updated successfully')
            return redirect(url_for('viewnotes',nid=nid))
        return render_template('updatenotes.html',notes_data=notes_data)
    except Exception as e:
        print('The error in updatenotes',str(e))
        flash('could not update notes')
        return redirect(url_for('viewallnotes'))

@app.route('/files/upload',methods=['GET','POST'])
def fileupload():
    if 'user' not in session:
        flash('pls login first')
        return redirect(url_for('login'))
    try:
        if request.method=='POST':
            file_data=request.files['userfile']
            fname=file_data.filename
            fdata=file_data.read()
            mydb.ping(reconnect=True)
            cursor=mydb.cursor(buffered=True)
            cursor.execute('insert into files(filename,filedata,userid) values(%s,%s,(select userid from user where useremail=%s))',[fname,fdata,session.get('user')])
            mydb.commit()
            cursor.close()
            flash('File uploaded successfully')
            return redirect(url_for('fileupload'))
        return render_template('fileupload.html')
    except Exception as e:
        print(str(e))
        flash('could not store file')
        return redirect(url_for('fileupload'))


@app.route('/files',methods=['GET'])
def view_files():
    if 'user' not in session:
        flash('Please login to view files')
        return redirect(url_for('login'))
    cursor=None
    try:
        user_email = session.get('user')
        mydb.ping(reconnect=True)
        cursor = mydb.cursor(buffered=True)
        cursor.execute('select * from files where userid=(select userid from user where useremail=%s)', [user_email])
        files_data=cursor.fetchall() #[(1,'python','pydesc',1,'2026-11-02'),(2,'java','javad',1,'2026-11-02')]
        return render_template('viewallfiles.html', files_data=files_data)
    except Exception as e:
        print(str(e))
        flash('Could not fetch file details')
        return redirect(url_for('dashboard'))
    finally:
        if cursor:
            cursor.close()


@app.route('/delete/files/<int:fid>', methods=['GET'])
def deletefiles(fid):
    if 'user' not in session:
        flash('Please login to logout')
        return redirect(url_for('login'))
    cursor = None
    try:
        user_email = session.get('user')
        mydb.ping(reconnect=True)
        cursor = mydb.cursor(buffered=True)
        cursor.execute(
            '''
            DELETE FROM files
            WHERE userid = (
                SELECT userid FROM user
                WHERE useremail = %s
            )
            AND filesid = %s
            ''',
            (user_email, fid)
        )
        deleted_count = cursor.rowcount
        mydb.commit()
        if deleted_count > 0:
            flash('File deleted successfully')
        else:
            flash('File not found')
        return redirect('/files')
    except Exception as e:
        mydb.rollback()
        print(e)
        flash('Could not delete file details')
        return redirect('/files')
    finally:
        if cursor:
            cursor.close()



@app.route('/files/view/<fid>',methods=['GET'])
def viewfile(fid):
    if 'user' not in session:
        flash('pls login to logout')
        return redirect(url_for('login'))
    cursor=None
    try:
        user_email=session.get('user')
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from files where  userid=(select userid from user where useremail=%s) and filesid=%s',[user_email,fid])
        files_data=cursor.fetchone() 
        array_data=BytesIO(files_data[2])
        return send_file(array_data,as_attachment=False,download_name=files_data[1])
    except Exception as e:
        print(e)
        flash('Could not fetch file details')
        return redirect(url_for('dashboard'))

    
@app.route('/files/download/<fid>',methods=['GET'])
def downloadfile(fid):
    if 'user' not in session:
        flash('pls login to logout')
        return redirect(url_for('login'))
    cursor=None
    try:
        user_email=session.get('user')
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from files where  userid=(select userid from user where useremail=%s) and filesid=%s',[user_email,fid])
        files_data=cursor.fetchone() 
        array_data=BytesIO(files_data[2])
        return send_file(array_data,as_attachment=True,download_name=files_data[1])
    except Exception as e:
        print(e)
        flash('Could not fetch file details')
        return redirect(url_for('dashboard'))


@app.route('/search',methods=['POST'])
def search():
    if 'user' not in session:
        flash('pls login to search')
        return redirect(url_for('login'))
    try:
        strg=['A-Z0-9a-z']
        pattern=re.compile(f'^{strg}',re.IGNORECASE) #'d' not like ''
        user_search=request.form['q'] #'p'
        if pattern.match(user_search):
            mydb.ping(reconnect=True)
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select * from Notes where (notesid like %s or title like %s or created_at like %s) and userid=(select userid from user where useremail=%s)',[user_search+'%',user_search+'%',user_search+'%',session.get('user')])
            search_result=cursor.fetchall()
            return render_template('searchresult.html',search_result=search_result)
        else:
            flash('Invalid search data')
            return redirect(url_for('dashboard'))
    except Exception as e:
        print(str(e))
        flash('could not search data')
        return redirect(url_for('dashboard'))


@app.route('/getexcel',methods=['GET'])
def getexcel():
    if 'user' not in session:
        flash('pls login to logout')
        return redirect(url_for('login'))
    cursor=None
    try:
        user_email=session.get('user')
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from Notes where  userid=(select userid from user where useremail=%s)',[user_email])
        notes_data=cursor.fetchall() #[(1,'python','pydesc',1,'2026-11-5'),(2,'mysql','mysqldesc',1,'2026-11-6')]
        array_data=[list(i) for i in notes_data]
        headings=['Notesid','Title','Desc','userid','Created_at']
        array_data.insert(0,headings)
        return excel.make_response_from_array(array_data,'xlsx',file_name='Excel_notesdata')
    except Exception as e:
        print(e)
        flash('Could not fetch notes details')
        return redirect(url_for('dashboard'))


@app.route('/forgotpassword',methods=['GET','POST'])
def forgotpassword():
    if request.method=='POST':
        forgot_email=request.form['useremail']
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select count(*) from user where useremail=%s',[forgot_email])
        db_response=cursor.fetchone() #(1,)
        if db_response[0]==1:
            subject='Reset link for snm Forgotpassword'
            resetlink=f"use the link : {url_for('newpassword', useremail=endata(forgot_email), _external=True)}"
            send_mail(to=forgot_email,subject=subject,body=resetlink)
            flash('Reset link has been sent to your mail')
            return redirect(url_for('forgotpassword'))
        elif db_response[0]==0:
            flash('No account found pls register')
            return redirect(url_for('login'))
        else:
            flash('something went wrong pls check')
            return redirect(url_for('login'))
    return render_template('forgotpassword.html')
@app.route('/newpassword/<useremail>',methods=['GET','POST'])
def newpassword(useremail):
    if request.method=='POST':
        npassword=request.form['newpassword']
        cpassword=request.form['confirm-password']
        if npassword!=cpassword:
            flash('password mismatch')
            return redirect(url_for('newpassword',useremail=useremail))
        de_serialized_email=dndata(useremail)
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('update user set userpassword=%s where useremail=%s',[npassword,de_serialized_email])
        mydb.commit()
        cursor.close()
        flash('Password updated successfully')
        return redirect(url_for('newpassword',useremail=useremail))
    return render_template('newpassword.html')
if __name__=="__main__":
    app.run(debug=True)