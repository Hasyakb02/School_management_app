# app.py - Clean version without debug prints
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from extensions import db  # Import from extensions
import os
from datetime import datetime
import csv
import io

def create_app():
    app = Flask(__name__)
    
    # Load configuration
    app.config.from_pyfile('config.py')
    
    # Ensure upload folder exists
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'students'), exist_ok=True)
    
    # Initialize db with app
    db.init_app(app)
    
    # Import models here to avoid circular imports
    from models import User, Student, Teacher, Class, Subject, Result

    # Helper function for grading
    def get_grade(score):
        if score >= 70:
            return 'A'
        elif score >= 60:
            return 'B'
        elif score >= 50:
            return 'C'
        elif score >= 45:
            return 'D'
        elif score >= 40:
            return 'E'
        else:
            return 'F'

    # Routes
    @app.route('/')
    def index():
        if 'user_id' in session:
            return redirect(url_for('dashboard'))
        return redirect(url_for('login'))

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            username = request.form['username']
            password = request.form['password']
            
            # First try to find by username
            user = User.query.filter_by(username=username).first()
            
            # If not found by username, try by email (for teachers)
            if not user:
                teacher = Teacher.query.filter_by(email=username).first()
                if teacher:
                    user = User.query.get(teacher.user_id)
            
            if user and check_password_hash(user.password, password):
                session['user_id'] = user.id
                session['username'] = user.username
                session['role'] = user.role
                
                # If teacher, also store teacher_id
                if user.role == 'teacher':
                    teacher = Teacher.query.filter_by(user_id=user.id).first()
                    if teacher:
                        session['teacher_id'] = teacher.id
                
                flash('Login successful!', 'success')
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid username or password', 'danger')
        
        return render_template('login.html')

    @app.route('/dashboard')
    def dashboard():
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        # Get statistics for dashboard
        total_students = Student.query.count()
        total_teachers = Teacher.query.count()
        total_classes = Class.query.count()
        total_subjects = Subject.query.count()
        
        # For teachers, show only their classes and students
        if session.get('role') == 'teacher':
            teacher = Teacher.query.get(session.get('teacher_id'))
            teacher_classes = Class.query.filter_by(class_teacher_id=teacher.id).all() if teacher else []
            teacher_students = Student.query.filter(Student.class_id.in_([c.id for c in teacher_classes])).count() if teacher_classes else 0
            
            return render_template('dashboard.html', 
                                 total_students=teacher_students,
                                 total_teachers=1,
                                 total_classes=len(teacher_classes),
                                 total_subjects=len(teacher.subjects) if teacher else 0)
        
        return render_template('dashboard.html', 
                             total_students=total_students,
                             total_teachers=total_teachers,
                             total_classes=total_classes,
                             total_subjects=total_subjects)

    @app.route('/teachers', methods=['GET', 'POST'])
    def teachers():
        if 'user_id' not in session or session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        if request.method == 'POST':
            name = request.form['name']
            email = request.form['email']
            phone = request.form['phone']
            subjects = request.form.getlist('subjects')
            
            # Check if email already exists
            existing_teacher = Teacher.query.filter_by(email=email).first()
            if existing_teacher:
                flash('A teacher with this email already exists', 'danger')
                return redirect(url_for('teachers'))
            
            # Use email as username for simplicity
            username = email
            
            # Check if username already exists
            if User.query.filter_by(username=username).first():
                flash('A user with this email already exists', 'danger')
                return redirect(url_for('teachers'))
            
            # Create user account for teacher
            teacher_user = User(
                username=username,
                role='teacher'
            )
            teacher_user.set_password('teacher123')
            db.session.add(teacher_user)
            db.session.flush()
            
            # Create teacher profile
            new_teacher = Teacher(
                user_id=teacher_user.id,
                name=name,
                email=email,
                phone=phone
            )
            db.session.add(new_teacher)
            
            # Add subjects teacher can teach
            for subject_id in subjects:
                subject = Subject.query.get(subject_id)
                if subject:
                    new_teacher.subjects.append(subject)
            
            db.session.commit()
            flash(f'Teacher added successfully! Login with email: {email}, Password: teacher123', 'success')
            return redirect(url_for('teachers'))
        
        teachers = Teacher.query.all()
        subjects = Subject.query.all()
        return render_template('teachers.html', teachers=teachers, subjects=subjects)

    @app.route('/delete_teacher/<int:id>', methods=['POST'])
    def delete_teacher(id):
        if 'user_id' not in session or session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        teacher_to_delete = Teacher.query.get_or_404(id)
        
        # Also delete the associated user account
        user_to_delete = User.query.get(teacher_to_delete.user_id)
        
        db.session.delete(teacher_to_delete)
        db.session.delete(user_to_delete)
        db.session.commit()
        
        flash('Teacher deleted successfully', 'success')
        return redirect(url_for('teachers'))

    @app.route('/edit_teacher/<int:id>', methods=['POST'])
    def edit_teacher(id):
        if 'user_id' not in session or session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        teacher_to_edit = Teacher.query.get_or_404(id)
        teacher_to_edit.name = request.form['name']
        teacher_to_edit.email = request.form['email']
        teacher_to_edit.phone = request.form['phone']
        
        # Update subjects
        subject_ids = request.form.getlist('subjects')
        teacher_to_edit.subjects = Subject.query.filter(Subject.id.in_(subject_ids)).all()
        
        db.session.commit()
        flash('Teacher updated successfully', 'success')
        return redirect(url_for('teachers'))

    @app.route('/reset_teacher_password/<int:teacher_id>', methods=['POST'])
    def reset_teacher_password(teacher_id):
        if 'user_id' not in session or session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        teacher = Teacher.query.get_or_404(teacher_id)
        new_password = request.form.get('new_password', 'teacher123')
        
        teacher_user = User.query.get(teacher.user_id)
        teacher_user.set_password(new_password)
        db.session.commit()
        
        flash(f'Password reset successfully for {teacher.name}. New password: {new_password}', 'success')
        return redirect(url_for('teachers'))

    @app.route('/students', methods=['GET', 'POST'])
    def students():
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        # Teachers can only view students, not add them
        if request.method == 'POST' and session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        if request.method == 'POST':
            if 'bulk_upload' in request.files:
                # Handle bulk upload
                file = request.files['bulk_upload']
                if file and file.filename.endswith('.csv'):
                    try:
                        stream = io.StringIO(file.stream.read().decode("UTF8"), newline=None)
                        csv_data = csv.reader(stream)
                        next(csv_data)  # Skip header
                        
                        success_count = 0
                        error_count = 0
                        
                        for row_num, row in enumerate(csv_data, start=2):
                            if len(row) >= 5:
                                admission_number = row[0].strip()
                                first_name = row[1].strip()
                                last_name = row[2].strip()
                                class_id = row[3].strip()
                                gender = row[4].strip()
                                
                                # Validate required fields
                                if not all([admission_number, first_name, last_name, class_id, gender]):
                                    error_count += 1
                                    continue
                                
                                # Check if admission number already exists
                                existing_student = Student.query.filter_by(admission_number=admission_number).first()
                                if existing_student:
                                    error_count += 1
                                    continue
                                
                                # Check if class exists
                                class_exists = Class.query.get(class_id)
                                if not class_exists:
                                    error_count += 1
                                    continue
                                
                                # Create student
                                student = Student(
                                    admission_number=admission_number,
                                    first_name=first_name,
                                    last_name=last_name,
                                    class_id=class_id,
                                    gender=gender
                                )
                                db.session.add(student)
                                success_count += 1
                            else:
                                error_count += 1
                        
                        db.session.commit()
                        flash(f'CSV import completed! {success_count} students added, {error_count} errors', 'success')
                        
                    except Exception as e:
                        db.session.rollback()
                        flash(f'Error processing CSV file: {str(e)}', 'danger')
                
                else:
                    flash('Invalid file format. Please upload a CSV file.', 'danger')
            else:
                # Add single student
                admission_number = request.form['admission_number']
                first_name = request.form['first_name']
                last_name = request.form['last_name']
                class_id = request.form['class_id']
                gender = request.form['gender']
                
                # Check if admission number already exists
                existing_student = Student.query.filter_by(admission_number=admission_number).first()
                if existing_student:
                    flash(f'Student with admission number {admission_number} already exists', 'danger')
                    return redirect(url_for('students'))
                
                # Handle photo upload
                photo = request.files['photo']
                photo_filename = None
                if photo and photo.filename:
                    filename = secure_filename(photo.filename)
                    # Create unique filename to avoid overwrites
                    unique_filename = f"{admission_number}_{filename}"
                    photo_path = os.path.join(app.config['UPLOAD_FOLDER'], 'students', unique_filename)
                    os.makedirs(os.path.dirname(photo_path), exist_ok=True)
                    photo.save(photo_path)
                    photo_filename = unique_filename
                
                new_student = Student(
                    admission_number=admission_number,
                    first_name=first_name,
                    last_name=last_name,
                    class_id=class_id,
                    gender=gender,
                    photo=photo_filename
                )
                
                db.session.add(new_student)
                db.session.commit()
                flash('Student added successfully', 'success')
            
            return redirect(url_for('students'))
        
        # Filter students for teachers (only their classes)
        if session.get('role') == 'teacher':
            teacher = Teacher.query.get(session.get('teacher_id'))
            teacher_classes = Class.query.filter_by(class_teacher_id=teacher.id).all() if teacher else []
            class_ids = [c.id for c in teacher_classes]
            students = Student.query.filter(Student.class_id.in_(class_ids)).all() if class_ids else []
        else:
            students = Student.query.all()
        
        classes = Class.query.all()
        return render_template('students.html', students=students, classes=classes)

    @app.route('/classes', methods=['GET', 'POST'])
    def classes():
        if 'user_id' not in session or session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        if request.method == 'POST':
            name = request.form['name']
            class_teacher_id = request.form['class_teacher_id'] or None
            
            new_class = Class(name=name, class_teacher_id=class_teacher_id)
            db.session.add(new_class)
            db.session.commit()
            flash('Class added successfully', 'success')
            return redirect(url_for('classes'))
        
        classes = Class.query.all()
        teachers = Teacher.query.all()
        return render_template('classes.html', classes=classes, teachers=teachers)

    @app.route('/delete_class/<int:id>', methods=['POST'])
    def delete_class(id):
        if 'user_id' not in session or session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        class_to_delete = Class.query.get_or_404(id)
        db.session.delete(class_to_delete)
        db.session.commit()
        flash('Class deleted successfully', 'success')
        return redirect(url_for('classes'))

    @app.route('/edit_class/<int:id>', methods=['POST'])
    def edit_class(id):
        if 'user_id' not in session or session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        class_to_edit = Class.query.get_or_404(id)
        class_to_edit.name = request.form['name']
        class_to_edit.class_teacher_id = request.form['class_teacher_id'] or None
        db.session.commit()
        flash('Class updated successfully', 'success')
        return redirect(url_for('classes'))

    @app.route('/subjects', methods=['GET', 'POST'])
    def subjects():
        if 'user_id' not in session or session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        if request.method == 'POST':
            name = request.form['name']
            code = request.form['code']
            
            existing_subject = Subject.query.filter_by(code=code).first()
            if existing_subject:
                flash('Subject with this code already exists', 'danger')
                return redirect(url_for('subjects'))
            
            new_subject = Subject(name=name, code=code)
            db.session.add(new_subject)
            db.session.commit()
            flash('Subject added successfully', 'success')
            return redirect(url_for('subjects'))
        
        subjects = Subject.query.all()
        return render_template('subjects.html', subjects=subjects)

    @app.route('/delete_subject/<int:id>', methods=['POST'])
    def delete_subject(id):
        if 'user_id' not in session or session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        subject_to_delete = Subject.query.get_or_404(id)
        db.session.delete(subject_to_delete)
        db.session.commit()
        flash('Subject deleted successfully', 'success')
        return redirect(url_for('subjects'))

    @app.route('/edit_subject/<int:id>', methods=['POST'])
    def edit_subject(id):
        if 'user_id' not in session or session.get('role') != 'headmaster':
            flash('Access denied', 'danger')
            return redirect(url_for('dashboard'))
        
        subject_to_edit = Subject.query.get_or_404(id)
        subject_to_edit.name = request.form['name']
        subject_to_edit.code = request.form['code']
        
        db.session.commit()
        flash('Subject updated successfully', 'success')
        return redirect(url_for('subjects'))

    @app.route('/results', methods=['GET', 'POST'])
    def results():
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        if request.method == 'POST':
            # Add or update results
            student_id = request.form['student_id']
            subject_id = request.form['subject_id']
            term = request.form['term']
            session_year = request.form['session']
            ca_score = request.form['ca_score']
            exam_score = request.form['exam_score']
            
            # Check if result already exists
            result = Result.query.filter_by(
                student_id=student_id, 
                subject_id=subject_id,
                term=term,
                session=session_year
            ).first()
            
            if result:
                result.ca_score = ca_score
                result.exam_score = exam_score
                result.total_score = int(ca_score) + int(exam_score)
            else:
                result = Result(
                    student_id=student_id,
                    subject_id=subject_id,
                    term=term,
                    session=session_year,
                    ca_score=ca_score,
                    exam_score=exam_score,
                    total_score=int(ca_score) + int(exam_score)
                )
                db.session.add(result)
            
            db.session.commit()
            flash('Result saved successfully', 'success')
            return redirect(url_for('results'))
        
        # Calculate positions if requested
        if 'calculate' in request.args:
            class_id = request.args.get('class_id')
            term = request.args.get('term')
            session_year = request.args.get('session')
            
            # Get all students in the class
            students = Student.query.filter_by(class_id=class_id).all()
            
            student_scores = []
            for student in students:
                # Get all results for this student in the specified term and session
                results = Result.query.filter_by(
                    student_id=student.id,
                    term=term,
                    session=session_year
                ).all()
                
                if results:
                    total_score = sum(result.total_score for result in results)
                    average = total_score / len(results)
                    student_scores.append({
                        'student': student,
                        'total': total_score,
                        'average': average
                    })
            
            # Sort by average score (descending)
            student_scores.sort(key=lambda x: x['average'], reverse=True)
            
            # Update positions
            for i, item in enumerate(student_scores):
                # Find the result records and update position
                results = Result.query.filter_by(
                    student_id=item['student'].id,
                    term=term,
                    session=session_year
                ).all()
                
                for result in results:
                    result.position = i + 1
                    result.class_average = item['average']
                
            db.session.commit()
            flash('Positions calculated successfully', 'success')
            return redirect(url_for('results', class_id=class_id, term=term, session=session_year))
        
        classes = Class.query.all()
        students = Student.query.all()
        subjects = Subject.query.all()
        
        # Filter results based on query parameters
        class_id = request.args.get('class_id')
        term = request.args.get('term')
        session_year = request.args.get('session')
        
        results_data = []
        selected_class = None
        
        if class_id and term and session_year:
            # Get the selected class for display
            selected_class = Class.query.get(class_id)
            
            results_data = db.session.query(Result, Student, Subject).\
                join(Student, Result.student_id == Student.id).\
                join(Subject, Result.subject_id == Subject.id).\
                filter(Student.class_id == class_id).\
                filter(Result.term == term).\
                filter(Result.session == session_year).\
                all()
        
        return render_template('results.html', 
                             classes=classes, 
                             students=students, 
                             subjects=subjects,
                             results_data=results_data,
                             selected_class=selected_class)

    @app.route('/report_cards')
    def report_cards():
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        # Get filter parameters
        class_id = request.args.get('class_id')
        term = request.args.get('term')
        session_year = request.args.get('session')
        
        if not all([class_id, term, session_year]):
            flash('Please select class, term, and session to generate report cards', 'info')
            return redirect(url_for('results'))
        
        # Get students in the selected class
        students = Student.query.filter_by(class_id=class_id).all()
        selected_class = Class.query.get(class_id)
        
        if not students:
            flash('No students found in the selected class', 'warning')
            return redirect(url_for('results'))
        
        # Get results for all students in this class/term/session
        report_data = []
        for student in students:
            student_results = Result.query.filter_by(
                student_id=student.id,
                term=term,
                session=session_year
            ).all()
            
            # Calculate totals
            total_score = sum(result.total_score for result in student_results)
            average_score = total_score / len(student_results) if student_results else 0
            
            # Get position
            position = student_results[0].position if student_results and student_results[0].position else None
            
            # Calculate grades for each subject
            subject_grades = []
            for result in student_results:
                subject_grades.append({
                    'subject': result.subject.name,
                    'score': result.total_score,
                    'grade': get_grade(result.total_score)
                })
            
            report_data.append({
                'student': student,
                'results': student_results,
                'subject_grades': subject_grades,
                'total_score': total_score,
                'average_score': average_score,
                'position': position,
                'overall_grade': get_grade(average_score)
            })
        
        # Sort by average score for ranking
        report_data.sort(key=lambda x: x['average_score'], reverse=True)
        
        return render_template('report_cards.html',
                             report_data=report_data,
                             class_name=selected_class.name,
                             term=term,
                             session=session_year,
                             get_grade=get_grade)

    @app.route('/print_report_cards')
    def print_report_cards():
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        # Get filter parameters
        class_id = request.args.get('class_id')
        term = request.args.get('term')
        session_year = request.args.get('session')
        student_id = request.args.get('student_id')
        
        if not all([class_id, term, session_year]):
            return redirect(url_for('report_cards'))
        
        # Get students - either specific student or all in class
        if student_id:
            students = Student.query.filter_by(id=student_id).all()
        else:
            students = Student.query.filter_by(class_id=class_id).all()
        
        selected_class = Class.query.get(class_id)
        
        # Get results for students
        report_data = []
        for student in students:
            student_results = Result.query.filter_by(
                student_id=student.id,
                term=term,
                session=session_year
            ).all()
            
            total_score = sum(result.total_score for result in student_results)
            average_score = total_score / len(student_results) if student_results else 0
            position = student_results[0].position if student_results and student_results[0].position else None
            
            # Calculate grades for each subject
            subject_grades = []
            for result in student_results:
                subject_grades.append({
                    'subject': result.subject.name,
                    'score': result.total_score,
                    'grade': get_grade(result.total_score)
                })
            
            report_data.append({
                'student': student,
                'results': student_results,
                'subject_grades': subject_grades,
                'total_score': total_score,
                'average_score': average_score,
                'position': position,
                'overall_grade': get_grade(average_score)
            })
        
        # Sort by average score
        report_data.sort(key=lambda x: x['average_score'], reverse=True)
        
        return render_template('print_report_cards.html',
                             report_data=report_data,
                             class_name=selected_class.name,
                             term=term,
                             session=session_year,
                             get_grade=get_grade)

    # Serve uploaded student photos
    @app.route('/uploads/students/<filename>')
    def uploaded_student_photo(filename):
        from flask import send_from_directory
        return send_from_directory(os.path.join(app.config['UPLOAD_FOLDER'], 'students'), filename)

    @app.route('/logout')
    def logout():
        session.clear()
        flash('You have been logged out', 'info')
        return redirect(url_for('login'))
    
    return app

# Create the app instance
app = create_app()

# Add admin user creation
def create_admin_user():
    with app.app_context():
        db.create_all()
        from models import User, Teacher
        
        # Create admin user
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin_user = User(
                username='admin',
                password=generate_password_hash('admin123'),
                role='headmaster'
            )
            db.session.add(admin_user)
            db.session.commit()
        
        # Check if test teacher already exists before creating
        test_teacher_email = 'teacher@school.com'
        existing_teacher = Teacher.query.filter_by(email=test_teacher_email).first()
        
        if not existing_teacher:
            # Check if user account already exists
            test_user = User.query.filter_by(username=test_teacher_email).first()
            if not test_user:
                teacher_user = User(
                    username=test_teacher_email,
                    password=generate_password_hash('teacher123'),
                    role='teacher'
                )
                db.session.add(teacher_user)
                db.session.flush()
                
                # Add to teachers table
                teacher_profile = Teacher(
                    user_id=teacher_user.id,
                    name='Test Teacher',
                    email=test_teacher_email,
                    phone='1234567890'
                )
                db.session.add(teacher_profile)
                db.session.commit()

if __name__ == '__main__':
    create_admin_user()
    app.run(debug=True, host='0.0.0.0', port=5000)