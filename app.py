from flask import Flask, render_template, request, redirect, url_for, session, flash, make_response
from flask_mysqldb import MySQL 
from flask_bcrypt import Bcrypt
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from flask_mail import Mail, Message
from dotenv import load_dotenv
import os
import re
import random

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('Flask_SECRET_KEY', '123')

serializer = URLSafeTimedSerializer(app.secret_key)

app.config["MYSQL_HOST"] = 'localhost'
app.config["MYSQL_USER"] = 'root'
app.config["MYSQL_PASSWORD"] = ''
app.config['MYSQL_DB'] = 'login'

app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
app.config['MAIL_DEFAULT_SENDER'] = app.config['MAIL_USERNAME']

mail= Mail(app)

mysql = MySQL(app)
bcrypt = Bcrypt(app)

def add_no_cache_headers(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = 0
    return response

@app.route('/') 
def index():
    return redirect(url_for('home'))

@app.route('/contacto', methods=['GET', 'POST'])
def contacto():
    if 'username' not in session:
        flash("Debes iniciar sesión para acceder a esta página", "warning")
        return redirect(url_for('login'))

    if request.method == 'POST':
        nombre = request.form['nombre']
        telefono = request.form['telefono']
        mensaje = request.form['mensaje']

        destinatario = "emanuelbastidas16@gmail.com"

        msg = Message(
            subject="Nuevo mensaje de contacto",
            sender=app.config['MAIL_DEFAULT_SENDER'],
            recipients=[destinatario]
        )
        msg.body = f"""
        Nombre: {nombre}
        Teléfono: {telefono}
        Mensaje: {mensaje}
        """

        try:
            mail.send(msg)
            flash("Mensaje enviado correctamente.", "success")
        except Exception as e:
            print(f"Error al enviar email: {e}")
            flash("Ocurrió un error al enviar el mensaje. Intenta de nuevo más tarde.", "danger")

        return redirect(url_for('contacto'))

    return render_template('contacto.html')

  

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        usuario = request.form['username']   
        password = request.form['password']

        cur = mysql.connection.cursor()
        cur.execute('SELECT * FROM usuarios WHERE usuario = %s', (usuario,))
        user = cur.fetchone()
        cur.close()

        if user and bcrypt.check_password_hash(user[3], password):
            session['username'] = usuario
            session['user_id'] = user[0]
            return redirect(url_for('home'))
        else:
            flash('Usuario o contraseña incorrecta')
            return redirect(url_for('login'))
        
    response = make_response(render_template('login.html'))   
    return add_no_cache_headers(response)

codigos_recuperacion = {}

@app.route('/recuperacion', methods=['GET', 'POST'])
def recuperacion():
    if request.method == 'POST':
        email = request.form['email']

        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM usuarios WHERE email = %s", (email,))
        user = cur.fetchone()
        cur.close()

        if user:
            # Generar código de 6 dígitos
            codigo = str(random.randint(100000, 999999))
            codigos_recuperacion[email] = codigo  # Guardar temporalmente

            # Enviar correo con el código
            msg = Message(
                subject="Código de recuperación",
                sender=app.config['MAIL_DEFAULT_SENDER'],
                recipients=[email]
            )
            msg.body = f"Tu código de recuperación es: {codigo}"

            try:
                mail.send(msg)
                flash("Se ha enviado un código de verificación a tu correo", "success")
            except Exception as e:
                print(f"Error al enviar email: {e}")
                flash("Ocurrió un error al enviar el código. Intenta más tarde.", "danger")
                return redirect(url_for('recuperacion'))

            return redirect(url_for('codigo', email=email))
        else:
            flash("El correo ingresado no está registrado", "danger")
            return redirect(url_for('recuperacion'))

    return render_template('recuperacion.html')


@app.route('/codigo/<string:email>', methods=['GET', 'POST'])
def codigo(email):
    if request.method == 'POST':
        codigo_ingresado = request.form['codigo']

        if email in codigos_recuperacion and codigos_recuperacion[email] == codigo_ingresado:
            # Código correcto, redirigir a editar
            del codigos_recuperacion[email]  # eliminar código usado
            return redirect(url_for('editar', email=email))
        else:
            flash("Código incorrecto", "danger")
            return redirect(url_for('codigo', email=email))

    return render_template('codigo.html', email=email)


@app.route('/editar/<string:email>', methods=['GET', 'POST'])
def editar(email):
    if request.method == 'POST':
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if password != confirm_password:
            flash("La contraseña no coincide", "danger")
            return redirect(url_for('editar', email=email))

        if re.search(r"[\'\"{}]", password):
            flash("La contraseña no puede contener los caracteres: ' \" { }", "danger")
            return redirect(url_for('editar', email=email))

        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        cur = mysql.connection.cursor()
        cur.execute("""
            UPDATE usuarios SET contraseña = %s WHERE email = %s
        """, (hashed_password, email))
        mysql.connection.commit()
        cur.close()

        flash("Contraseña actualizada correctamente, ahora puedes iniciar sesión", "success")
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("SELECT usuario FROM usuarios WHERE email = %s", (email,))
    user = cur.fetchone()
    cur.close()

    if not user:
        flash("Correo no encontrado", "danger")
        return redirect(url_for('recuperacion'))

    return render_template('editar.html', email=email, usuario=user[0])


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        usuario = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if password != confirm_password:
            flash('Las contraseñas no coinciden')
            return redirect(url_for('register'))
        
        if re.search(r"[\'\"{}]", password):
            flash('La contraseña no puede contener los caracteres: \' " { }')
            return redirect(url_for('register'))

        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        cur = mysql.connection.cursor()
        cur.execute('INSERT INTO usuarios (usuario, email, contraseña) VALUES (%s, %s, %s)', 
                    (usuario, email, hashed_password))
        mysql.connection.commit()
        cur.close()

        flash('Registro exitoso')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/edit/<int:id>', methods=['POST', 'GET'])
def edit_user(id):
    if request.method == 'POST':
        usuario = request.form['name']
        email = request.form['email']
        cur = mysql.connection.cursor()
        cur.execute("UPDATE usuarios SET usuario = %s, email = %s WHERE id = %s", (usuario, email, id))
        mysql.connection.commit()
        cur.close()
        return redirect(url_for('home'))
    else:
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM usuarios WHERE id = %s",(id,))
        data = cur.fetchone()
        cur.close()
        return render_template('edit.html', user=data)
    
@app.route('/delete/<int:id>')
def delete_user(id):
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM usuarios WHERE id = %s", (id,))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('home'))

@app.route('/home')
def home():
    if 'username' not in session:
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM usuarios")
    users = cur.fetchall()
    cur.close()
    response = make_response(render_template('home.html', users=users))
    return add_no_cache_headers(response)

@app.route('/logout')
def logout():
    session.pop('username', None)
    response = make_response(redirect(url_for('login')))   
    return add_no_cache_headers(response)
   

if __name__ =='__main__':
    app.run(debug=True)