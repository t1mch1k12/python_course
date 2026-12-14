
import os
from dotenv import load_dotenv

from flask import (
    Flask,
    request,
    redirect,
    url_for,
    session,
    flash
)

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text, UniqueConstraint
from werkzeug.security import generate_password_hash, check_password_hash

# Загружаем переменные окружения
load_dotenv()

app = Flask(__name__)

# Настройки приложения
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-key")

# Подключение к MySQL
app.config["SQLALCHEMY_DATABASE_URI"] = (
    f"mysql+pymysql://{os.getenv('DB_USER')}:"
    f"{os.getenv('DB_PASSWORD')}@"
    f"{os.getenv('DB_HOST', 'localhost')}:"
    f"{os.getenv('DB_PORT', '3306')}/"
    f"{os.getenv('DB_NAME')}"
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Инициализация базы данных
db = SQLAlchemy(app)


# Таблица связи постов и тегов
post_tags = db.Table(
    "post_tags",
    db.Column(
        "post_id",
        db.Integer,
        db.ForeignKey("posts.id", ondelete="CASCADE"),
        primary_key=True
    ),
    db.Column(
        "tag_id",
        db.Integer,
        db.ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True
    )
)


# Модель пользователя
class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )
    password = db.Column(db.String(255), nullable=False)

    posts = db.relationship(
        "Post",
        backref="author",
        cascade="all, delete-orphan",
        passive_deletes=True
    )


# Модель публикации
class Post(db.Model):
    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    likes = db.relationship(
        "Like",
        backref="post",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

    tags = db.relationship(
        "Tag",
        secondary=post_tags,
        backref="posts"
    )


# Модель тега
class Tag(db.Model):
    __tablename__ = "tags"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )


# Модель лайка
class Like(db.Model):
    __tablename__ = "likes"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    post_id = db.Column(
        db.Integer,
        db.ForeignKey("posts.id", ondelete="CASCADE"),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "post_id",
            name="unique_user_post_like"
        ),
    )


# Главная страница
@app.route("/")
def index():
    posts = Post.query.order_by(Post.id.desc()).all()
    return {
        "posts": [
            {
                "id": p.id,
                "title": p.title,
                "content": p.content,
                "author": p.author.username,
                "likes": len(p.likes),
                "tags": [tag.name for tag in p.tags]
            }
            for p in posts
        ]
    }


# Регистрация
@app.route("/register", methods=["POST"])
def register():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    if not username or not password:
        return "Заполните все поля", 400

    if User.query.filter_by(username=username).first():
        return "Пользователь уже существует", 409

    user = User(
        username=username,
        password=generate_password_hash(password)
    )

    db.session.add(user)
    db.session.commit()

    return "Регистрация успешна!"


# Авторизация
@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    user = User.query.filter_by(username=username).first()

    if user and check_password_hash(user.password, password):
        session.clear()
        session["user_id"] = user.id
        return "Вы успешно вошли!"

    return "Неверный логин или пароль", 401


# Выход из аккаунта
@app.route("/logout")
def logout():
    session.clear()
    return "Вы вышли из аккаунта"


# Создание поста
@app.route("/create-post", methods=["POST"])
def create_post():
    user_id = session.get("user_id")

    if not user_id:
        return "Сначала войдите в аккаунт", 401

    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    tag_names = request.form.get("tags", "").split(",")

    if not title or not content:
        return "Заполните заголовок и текст", 400

    post = Post(
        title=title,
        content=content,
        user_id=user_id
    )

    for name in tag_names:
        name = name.strip()

        if name:
            tag = Tag.query.filter_by(name=name).first()

            if not tag:
                tag = Tag(name=name)
                db.session.add(tag)

            post.tags.append(tag)

    db.session.add(post)
    db.session.commit()

    return "Пост успешно создан!"


# Добавление лайка
@app.route("/like/<int:post_id>", methods=["POST"])
def like_post(post_id):
    user_id = session.get("user_id")

    if not user_id:
        return "Сначала войдите в аккаунт", 401

    post = db.session.get(Post, post_id)

    if not post:
        return "Пост не найден", 404

    existing_like = Like.query.filter_by(
        user_id=user_id,
        post_id=post_id
    ).first()

    if existing_like:
        return "Вы уже поставили лайк!", 409

    new_like = Like(
        user_id=user_id,
        post_id=post_id
    )

    db.session.add(new_like)

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return "Не удалось поставить лайк", 409

    return "Лайк поставлен!"


# Удаление лайка
@app.route("/unlike/<int:post_id>", methods=["POST"])
def unlike_post(post_id):
    user_id = session.get("user_id")

    if not user_id:
        return "Сначала войдите в аккаунт", 401

    like = Like.query.filter_by(
        user_id=user_id,
        post_id=post_id
    ).first()

    if not like:
        return "Лайк не найден", 404

    db.session.delete(like)
    db.session.commit()

    return "Лайк удалён!"


# Удаление поста
@app.route("/delete-post/<int:post_id>", methods=["POST"])
def delete_post(post_id):
    user_id = session.get("user_id")

    if not user_id:
        return "Сначала войдите в аккаунт", 401

    post = db.session.get(Post, post_id)

    if not post:
        return "Пост не найден", 404

    if post.user_id != user_id:
        return "Вы не можете удалить чужой пост", 403

    db.session.delete(post)
    db.session.commit()

    return "Пост и связанные данные удалены!"


# Создание таблиц
@app.route("/init-db")
def init_db():
    db.create_all()
    return "Таблицы успешно созданы!"


# Проверка подключения к MySQL
@app.route("/test-db")
def test_db():
    try:
        db.session.execute(text("SELECT 1"))
        return "MySQL работает!"
    except Exception as e:
        db.session.rollback()
        return f"Ошибка подключения: {e}", 500


# Запуск приложения
if __name__ == "__main__":
    app.run(debug=True)
