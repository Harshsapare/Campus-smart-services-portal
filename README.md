# Campus Smart Services Portal

A full-stack campus management platform built with Django and an Android application. It brings student services, campus administration, and hotel food management together in one platform.

**Live Demo:** https://campus-smart-services-portal.onrender.com

## Android Application

Download the Android app:

[**Download Campus Smart Services Portal – Android v1.0.0**](https://github.com/Harshsapare/Campus-smart-services-portal/releases/tag/v1.0.0)

- **Latest Version:** v1.0.0
- **Platform:** Android
- **Release Type:** Initial Release

Visit the GitHub Releases page to download the APK and view release details.

**GitHub Repository:** https://github.com/Harshsapare/Campus-smart-services-portal

## Features

### Student Services
- Student registration and login
- Student dashboard and profile management
- Student profile image upload
- Campus complaint submission and status tracking
- Food menu browsing and multi-item food ordering
- Food order tracking and cancellation
- Campus event listing and registration
- Event capacity and seat tracking
- Hostel service requests and status tracking
- Campus notices and announcements
- Password reset with OTP verification
- Fee details access

### Administration
- Django Admin panel
- Campus Admin dashboard
- Student and campus service management
- Complaint, food, event, hostel and notice management

### Hotel Manager
- Separate Hotel Manager login
- Hotel Manager dashboard
- Food item management
- Food category management
- Food order management
- Order status updates

### Android Application
- Android application integrated with the live Django website
- Student and Hotel Manager login
- Native Android bottom navigation
- Student navigation: Dashboard, Fee Details, More and Profile
- Hotel Manager navigation: Dashboard, Orders and More
- Access to existing campus services through WebView
- Image and file upload support
- Login session and cookie management
- Android back-button navigation support

## Technologies Used

### Web Application
- Python 3.13
- Django
- HTML5
- CSS3
- SQLite (local development)
- Neon PostgreSQL (production database)
- Pillow
- Gunicorn
- WhiteNoise
- dj-database-url

### Android Application
- Kotlin
- Android Studio
- Jetpack Compose
- Material 3
- Android WebView

## Project Modules

### Accounts
Handles student registration, authentication, profiles and password management.

### Complaints
Allows students to submit complaints and track their status.

### Food Services
Supports food menu management, food categories, multi-item ordering, order history and order status tracking.

### Events
Allows students to view events, register and check available seats.

### Hostel Services
Allows students to submit hostel-related requests and track their status.

### Notices
Displays important campus announcements.

### Administration
Provides Django Admin and Campus Admin interfaces for managing campus services.

### Hotel Manager
Provides a separate management portal for food items, categories and food orders.

### Android Application
Provides mobile access to the campus portal through an Android application with native navigation and WebView integration.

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

The Android application is maintained separately in its Android Studio project.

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
| Student Profile | /profile/ |
| Student Fee Details | /my-fees/ |
| Django Admin | /admin/ |
| Campus Admin | /campus-admin/ |
| Hotel Manager | /hotel-manager/ |

## Android Application

The Android application provides mobile access to the existing campus management website.

**Main capabilities:**
- Student and Hotel Manager portal access
- Role-based bottom navigation
- WebView-based website integration
- Image and file upload support
- Session cookie handling
- Native Android navigation controls

The Android application is developed separately using Android Studio and Kotlin.

## Database

The application uses SQLite for local development and Neon PostgreSQL for production.

Django migrations manage the database schema. The deployed website uses the Neon PostgreSQL database.

## Deployment

The web application is deployed using Render and connected to the GitHub repository.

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

- Email notifications
- Online payment integration
- Advanced administrator reports
- Search and filtering
- Student feedback and ratings
- Further Android application enhancements

## Author

**Harsha Sapare**

GitHub: https://github.com/Harshsapare
