from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from extensions import db, whooshee
from models.course import Course
from models.lesson import Lesson
from models.module import Module
from forms import SearchForm

search_bp = Blueprint("search", __name__, url_prefix="/search")

@search_bp.route("/", methods=["GET", "POST"])
@login_required
def search():
    form = SearchForm()
    results = {}
    query = ""
    search_type = "all"
    
    if form.validate_on_submit() or request.args.get('q'):
        query = form.query.data if form.validate_on_submit() else request.args.get('q')
        search_type = form.search_type.data if form.validate_on_submit() else request.args.get('type', 'all')
        
        if len(query.strip()) < 2:
            flash("Search query must be at least 2 characters long.", "error")
            return render_template("search/results.html", form=form, results=results, query=query, search_type=search_type)
        
        # Perform search based on type
        if search_type == 'all' or search_type == 'courses':
            courses = Course.query.filter(
                Course.is_active == True
            ).whooshee_search(query).all()
            results['courses'] = courses
        
        if search_type == 'all' or search_type == 'modules':
            modules = Module.query.filter(
                Module.is_active == True
            ).whooshee_search(query).all()
            results['modules'] = modules
        
        if search_type == 'all' or search_type == 'lessons':
            lessons = Lesson.query.filter(
                Lesson.is_active == True
            ).whooshee_search(query).all()
            results['lessons'] = lessons
    
    return render_template("search/results.html", form=form, results=results, query=query, search_type=search_type)

@search_bp.route("/api/suggestions")
@login_required
def suggestions():
    """Provide search suggestions for autocomplete"""
    query = request.args.get('q', '')
    
    if len(query) < 2:
        return jsonify({'suggestions': []})
    
    suggestions = []
    
    # Search courses
    courses = Course.query.filter(
        Course.is_active == True
    ).whooshee_search(query).limit(5).all()
    
    for course in courses:
        suggestions.append({
            'title': course.title,
            'type': 'course',
            'url': url_for('courses.course_detail', id=course.id),
            'description': course.description[:100] + '...' if len(course.description) > 100 else course.description
        })
    
    # Search lessons
    lessons = Lesson.query.filter(
        Lesson.is_active == True
    ).whooshee_search(query).limit(5).all()
    
    for lesson in lessons:
        suggestions.append({
            'title': lesson.title,
            'type': 'lesson',
            'url': url_for('courses.lesson_detail', id=lesson.id),
            'description': lesson.content[:100] + '...' if len(lesson.content) > 100 else lesson.content
        })
    
    return jsonify({'suggestions': suggestions[:10]})  # Limit to 10 suggestions