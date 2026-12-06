# Campus Smart Services Portal

A Django-based campus management web application that brings essential student services, campus administration and hotel food management together in one platform.

**Live Demo:** https://campus-smart-services-portal.onrender.com

## Features

### Student Services
- Student registration and login
- Student dashboard and profile management
- Profile image upload
- Campus complaint submission and status tracking
- Food menu browsing and multi-item food ordering
- Food order tracking and cancellation
- Campus event listing and registration
- Event capacity and seat tracking
- Hostel service requests and status tracking
- Campus notices and announcements
- Password reset with OTP verification

### Administration
- Django Admin panel
- Campus Admin dashboard
- Student and campus service management
- Complaint, food, event, hostel and notice management

### Hotel Manager
- Separate Hotel Manager login
- Hotel Manager dashboard
- Food item management
- Food order management and status updates

## Technologies Used

- Python 3.13
- Django
- HTML5
- CSS3
- SQLite (local development)
- PostgreSQL (production database)
- Neon PostgreSQL
- Pillow
- Gunicorn
- WhiteNoise
- dj-database-url

## Project Modules

### Accounts
Handles student registration, authentication, profiles and password management.

### Complaints
Allows students to submit complaints and track their status.

### Food Services
Supports food menu management, multi-item ordering, order history and order status tracking.

### Events
Allows students to view events, register and check available seats.

### Hostel Services
Allows students to submit hostel-related requests and track their status.

### Notices
Displays important campus announcements.

### Administration
Provides Django Admin and Campus Admin interfaces for managing campus services.

### Hotel Manager
Provides a separate management portal for food items and food orders.

## Project Structure

```text
Campus-smart-services-portal/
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
├── requirements.txt
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Harshsapare/Campus-smart-services-portal.git
cd Campus-smart-services-portal
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the environment (Windows)

```bash
.venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Apply database migrations

```bash
python manage.py migrate
```

### 6. Create an administrator account

```bash
python manage.py createsuperuser
```

### 7. Start the development server

```bash
python manage.py runserver
```

Open: http://127.0.0.1:8000/

## Application Portals

| Portal | URL |
|---|---|
| Main Website | https://campus-smart-services-portal.onrender.com/ |
| Student Dashboard | /dashboard/ |
| Django Admin | /admin/ |
| Campus Admin | /campus-admin/ |
| Hotel Manager | /hotel-manager/ |

## Database

The application uses SQLite for local development and Neon PostgreSQL for production.

Django migrations manage the database schema. The deployed website uses the Neon PostgreSQL database.

## Deployment

The application is deployed using Render and connected to the GitHub repository.

- **Source Code:** GitHub
- **Hosting:** Render
- **Production Database:** Neon PostgreSQL
- **Deployment:** Automatic deployment from the GitHub master branch

## Security

- Django authentication and session management
- Role-based access for students, administrators and hotel managers
- Students can access only their own service records
- CSRF protection for forms
- Password hashing through Django authentication
- Sensitive configuration stored using environment variables

## Future Improvements

- Android application using WebView
- Email notifications
- Online payment integration
- Advanced administrator reports
- Search and filtering
- Student feedback and ratings

## Author

**Harsha Sapare**

GitHub: https://github.com/Harshsapare
