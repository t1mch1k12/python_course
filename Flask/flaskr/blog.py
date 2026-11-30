import sqlite3
from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for
)
from werkzeug.exceptions import abort

from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('blog', __name__)

@bp.route('/')
def index():
    q = request.args.get('q', '').strip()
    sort = request.args.get('sort', 'new')
    order = 'ASC' if sort == 'old' else 'DESC'
    db = get_db()
    posts = db.execute(
        'SELECT p.id, title, body, created, author_id, username, tags,'
        ' (SELECT COUNT(*) FROM likes l WHERE l.post_id = p.id) AS like_count'
        ' FROM post p JOIN user u ON p.author_id = u.id'
        ' WHERE title LIKE ?'
        f' ORDER BY created {order}, p.id {order}',
        (f'%{q}%',)
    ).fetchall()
    return render_template('blog/index.html', posts=posts, q=q, sort=sort)

@bp.route('/create', methods=('GET', 'POST'))
@login_required
def create():
    if request.method == 'POST':
        title = request.form['title']
        body = request.form['body']
        tags = ','.join(
        t.strip() for t in request.form.get('tags', '').split(',') if t.strip()
        )
        error = None

        if not title:
            error = 'Title is required.'

               if error is not None:
            flash(error, 'error')
        else:
            db = get_db()
            try:
                db.execute(
                    'INSERT INTO post (title, body, author_id)'
                    ' VALUES (?, ?, ?)',
                    (title, body, tags, g.user['id'])
                )
                db.commit()
            except sqlite3.Error:
                flash('Не удалось сохранить пост', 'error')
                return redirect(url_for('blog.create'))
            return redirect(url_for('blog.index'))
    return render_template('blog/create.html')

def get_post(id, check_author=True):
    post = get_db().execute(
        'SELECT p.id, title, body, created, author_id, username'
        ' FROM post p JOIN user u ON p.author_id = u.id'
        ' WHERE p.id = ?',
        (id,)
    ).fetchone()

    if post is None:
        abort(404, f"Post id {id} doesn't exist.")

    if check_author and post['author_id'] != g.user['id']:
        abort(403)

    return post

@bp.route('/<int:id>/update', methods=('GET', 'POST'))
@login_required
def update(id):
    post = get_post(id)

    if request.method == 'POST':
        title = request.form['title']
        body = request.form['body']
        error = None

        if not title:
            error = 'Title is required.'

        if error is not None:
            flash(error)
        else:
            db = get_db()
            db.execute(
                'UPDATE post SET title = ?, body = ?'
                ' WHERE id = ?',
                (title, body, id)
            )
            db.commit()
            return redirect(url_for('blog.index'))

    return render_template('blog/update.html', post=post)

@bp.route('/<int:id>/delete', methods=('POST',))
@login_required
def delete(id):
    get_post(id)
    db = get_db()
    db.execute('DELETE FROM likes WHERE post_id = ?', (id,))
    db.execute('DELETE FROM post WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('blog.index'))

@bp.route('/like/<int:id>', methods=('POST',))
@login_required
def like(id):
    get_post(id, check_author=False)
    db = get_db()
    db.execute(
        'INSERT OR IGNORE INTO likes (post_id, user_id) VALUES (?, ?)',
        (id, g.user['id'])
    )
    db.commit()
    return redirect(request.referrer or url_for('blog.index'))

@bp.route('/user/<username>')
def user(username):
    db = get_db()
    author = db.execute(
        'SELECT id, username FROM user WHERE username = ?', (username,)
    ).fetchone()
    if author is None:
        abort(404, f"User {username} doesn't exist.")
    posts = db.execute(
        'SELECT p.id, title, body, created, author_id, username, tags,'
        ' (SELECT COUNT(*) FROM likes l WHERE l.post_id = p.id) AS like_count'
        ' FROM post p JOIN user u ON p.author_id = u.id'
        ' WHERE author_id = ?'
        ' ORDER BY created DESC',
        (author['id'],)
    ).fetchall()
    return render_template('blog/index.html', posts=posts, profile=author['username'])
