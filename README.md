
 🏥 Hospital Queue & Billing Management System

# 🏥 Hospital Queue & Billing Management 

A modern, responsive hospital management platform designed to streamline patient registration, departmental queue management, clinical workflows, pharmacy operations, billing and patient notifications.

The system aims to reduce patient waiting times, improve hospital workflow coordination, simplify billing operations and provide healthcare staff with a centralized platform for managing daily activities.

---

## 📌 Project Overview

The **Hospital Queue & Billing Management System** is a web-based application developed to improve the efficiency of hospital operations.

It provides different interfaces and permissions for hospital staff, allowing each department to manage its responsibilities while sharing relevant patient and visit information through a centralized database.

The platform supports the patient journey from registration to consultation, billing and pharmacy services.

## ✨ Key Features

### 👥 User Authentication & Role Management
- Secure staff login and authentication.
- Role-based access control.
- Dedicated dashboards for different hospital departments.
- User account and profile management.

### 🧑‍⚕️ Patient Management
- Register new patients.
- Generate unique patient identification numbers.
- Search and retrieve patient records.
- Update patient information.
- View patient visit history.

### 🎫 Queue Management
- Generate departmental queue tickets.
- Track patients waiting in different departments.
- Call the next patient.
- Update queue status.
- Support urgent and emergency prioritization.
- Monitor patient movement between departments.

### 🩺 Nursing & Triage
- Record patient vital signs.
- Capture symptoms and initial assessments.
- Record blood pressure, temperature, weight and height.
- Forward patients for clinical consultation.

### 🩻 Clinical Consultation
- Manage patient consultations.
- Record diagnoses and treatment plans.
- Create prescriptions.
- Manage clinical notes.
- Refer patients for additional services.

### 💊 Pharmacy Management
- Manage medicine inventory.
- Track available medicine quantities.
- Receive prescriptions from clinicians.
- Record medicine dispensing.
- Monitor low-stock medicines.

### 💳 Billing & Payments
- Generate patient invoices.
- Calculate service and medication charges.
- Record cash payments.
- Support M-Pesa payment integration.
- Support card and insurance payment workflows.
- Generate payment receipts.
- Track outstanding balances and payment history.

### 📩 SMS Notifications
- Send patient registration confirmations.
- Send queue notifications.
- Notify patients when they are approaching their turn.
- Send payment confirmations.
- Integrate with Africa's Talking SMS gateway.

### 📊 Reports & Analytics
- Daily patient registration statistics.
- Departmental queue reports.
- Consultation statistics.
- Pharmacy inventory reports.
- Revenue and payment reports.
- Outstanding invoice reports.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| React.js | Frontend development |
| Vite | Frontend build tool |
| Tailwind CSS | Responsive user interface |
| Django | Backend framework |
| Django REST Framework | REST API development |
| PostgreSQL | Relational database |
| JWT | Authentication |
| Axios | Frontend API communication |
| Africa's Talking | SMS notifications |



| Lucide React | Icons |
| Git & GitHub | Version control |


---

## 🏗️ System Architecture

The application follows a client-server architecture.

```text
                 ┌──────────────────────┐
                 │     React Frontend   │
                 │   Vite + Tailwind    │
                 └──────────┬───────────┘
                            │
                         REST API
                            │
                 ┌──────────▼───────────┐
                 │     Django Backend   │
                 │   Django REST API    │
                 └──────────┬───────────┘
                            │
          ┌─────────────────┼──────────────────┐
          │                 │                  │
    ┌─────▼─────┐    ┌──────▼──────┐    ┌──────▼──────┐
    │PostgreSQL │    │ Africa's    │    │ Payment     │
    │ Database  │    │ Talking SMS │    │ Providers   │
    └───────────┘    └─────────────┘    └─────────────┘
```

## 📁 Project Structure

```text
hospital-system/
│
├── backend/
│   ├── config/
│   ├── accounts/
│   ├── patients/
│   ├── queues/
│   ├── triage/
│   ├── consultation/
│   ├── pharmacy/
│   ├── billing/
│   ├── notifications/
│   ├── reports/
│   ├── manage.py
│   └── requirements.txt
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── layouts/
│   │   ├── services/
│   │   ├── context/
│   │   ├── hooks/
│   │   └── App.jsx
│   ├── package.json
│   └── vite.config.js
│
├── .gitignore
└── README.md
```

## ⚙️ Installation & Setup

### Prerequisites

Install the following before running the project:

- Python 3.10+
- Node.js and npm
- PostgreSQL
- Git

### 1. Clone the repository

```bash

git clone https://github.com/Wanjiru-R/hospital-queue-billing-sy
git clone https://github.com/Wanjiru-R/hospital-queue-billing-system.git


cd hospital-queue-billing-system
```

### 2. Backend setup

Navigate to the backend directory:

```bash
cd backend
```

Create and activate a virtual environment:

```bash
python3 -m venv myenv

source myenv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file inside the backend directory:

```env
SECRET_KEY=your-django-secret-key
DEBUG=True

DB_NAME=hospital_db
DB_USER=hospital_user
DB_PASSWORD=your-database-password
DB_HOST=localhost
DB_PORT=5432

AT_USERNAME=sandbox
AT_API_KEY=your-africas-talking-api-key
```

Configure PostgreSQL and ensure the database credentials match your `.env` settings.

### 4. Run database migrations

```bash
python manage.py makemigrations

python manage.py migrate
```

Create an administrator account:

```bash
python manage.py createsuperuser
```

Start the backend server:

```bash
python manage.py runserver
```

Backend development server:

`http://127.0.0.1:8000/`

### 5. Frontend setup

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create a `.env` file:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api
```

Start the frontend:

```bash
npm run dev
```

Frontend development server:

`http://localhost:5173/`

---

## 👨‍💼 System User Roles

| Role | Responsibilities |
|---|---|
| Administrator | Manage users, permissions and system operations |
| Receptionist | Register patients and create visits |
| Nurse | Perform patient triage and record vital signs |
| Clinician | Conduct consultations and prescribe medication |
| Pharmacist | Manage medicine inventory and dispensing |
| Billing Officer | Generate invoices and manage payments |

## 🔄 Patient Workflow

```text
Patient Registration
        │
        ▼
   Queue Ticket
        │
        ▼
   Nursing / Triage
        │
        ▼
 Clinical Consultation
        │
        ▼
 Prescription / Treatment
        │
        ▼
   Billing & Payment
        │
        ▼
 Pharmacy Dispensing
        │
        ▼
    Visit Completion
```

*The actual workflow may vary depending on hospital procedures, including whether payment is required before or after pharmacy services.*

## 🔐 Security Considerations

The system is designed with the following security principles:

- JWT-based authentication.
- Role-based API permissions.
- Secure environment variable management.
- Password hashing through Django authentication.
- Server-side validation of submitted data.
- Protected patient and financial records.
- Backend verification of payment transactions.
- Restricted access to sensitive medical information.

**Note:** Production deployment requires HTTPS, secure secret management, database backups, audit logging, and appropriate healthcare data protection controls.

## 🚀 Future Improvements

- Real-time queue updates using WebSockets.
- Progressive Web App (PWA) support.
- Automated appointment scheduling.
- Advanced hospital analytics.
- Electronic medical records integration.
- Automated SMS reminders.
- Improved payment gateway integrations.
- Mobile application using React Native.
- Automated report generation and PDF exports.

## 🧪 Testing

Backend tests:

```bash
cd backend
python manage.py test
```

Frontend production build:

```bash
cd frontend
npm run build
```

## 🤝 Contributing

Contributions, suggestions and improvements are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Commit your changes.
4. Push your branch.
5. Open a Pull Request.

```bash
git checkout -b feature/your-feature

git add .

git commit -m "Add your feature"

git push origin feature/your-feature
```

## 📄 License

This project is currently available for educational and development purposes. A formal open-source license can be added when the project's distribution terms are decided.

## 👩‍💻 Author
 
**Risper Wanjiru**

Software Developer | Full-Stack Development

- GitHub: [YOUR GITHUB PROFILE](https://github.com/Wanjiru-R)

**YOUR NAME**

Software Developer | Full-Stack Development

- GitHub: [YOUR GITHUB PROFILE](https://github.com/YOUR_USERNAME)

- Project: Hospital Queue & Billing Management System

---

⭐ If you find this project useful, consider giving the repository a star!

**Built to improve healthcare operations through technology.**
