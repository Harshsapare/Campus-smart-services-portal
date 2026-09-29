# Campus Smart Services Portal

A Django-based campus management web application that brings common student services together in one platform.

## Features

- Student registration and login
- Student dashboard
- Student profile management
- Profile image upload
- Campus complaint submission and status tracking
- Food menu and multi-item food ordering
- Food order status tracking
- Food order cancellation
- Campus event listing and registration
- Event capacity and seat tracking
- Hostel service requests
- Hostel request status tracking
- Campus notices and announcements
- Django Admin panel for management

## Technologies Used

- Python
- Django
- HTML
- CSS
- SQLite
- Pillow

## Project Modules

### Accounts
Handles student registration, login, dashboard and profile management.

### Complaints
Allows students to submit complaints and track their status.

### Food Services
Allows students to view available food items, place multiple-item orders and track order status.

### Events
Allows students to view upcoming events, register for events and check available seats.

### Hostel Services
Allows students to submit hostel-related requests and track their status.

### Notices
Displays important campus announcements to students.

## Project Structure

```text
campus_smart_portal/
├── manage.py
├── config/
├── accounts/
├── complaints/
├── food/
├── events/
├── hostel/
├── notices/
├── templates/
├── static/
├── media/
└── README.md

## Installation

1. Clone the repository

git clone <your-github-repository-url>
cd campus_smart_portal

2. Create a virtual environment

python -m venv venv

3. Activate the virtual environment
Windows:

venv\Scripts\activate

4. Install dependencies

pip install -r requirements.txt

5. Apply migrations

python manage.py migrate

6. Create an admin account

python manage.py createsuperuser

7. Start the development server

python manage.py runserver

Open:
http://127.0.0.1:8000/


## Admin Panel

The Django administration panel is available at:

http://127.0.0.1:8000/admin/

## Administrators can manage:

Students
Complaints
Food items
Food orders
Events
Event registrations
Hostel requests
Notices


## Student Workflow:

Register
   ↓
Login
   ↓
Dashboard
   ↓
Campus Services
   ├── Complaints
   ├── Food Services
   ├── Events
   ├── Hostel Services
   └── Notices


## Database:

The project uses SQLite for development.
Database migrations are managed using Django's migration system.

## Security:

Django authentication is used for student accounts.
Login is required for student service pages.
Students can access only their own complaints, orders and hostel requests.
Django CSRF protection is enabled for forms.
Sensitive/local files are excluded using .gitignore.


## Future Improvements:
## Possible future improvements include:

Email notifications
Online payment integration
Advanced administrator reports
Search and filtering
Student feedback and ratings
Deployment to a production server


## Author

**Harsha Sapare**
Developed as a Django web development project.

git clone https://github.com/Harshsapare/Campus-smart-services-portal.git
