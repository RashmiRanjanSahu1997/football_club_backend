# Football Club Python Backend

 Tech Stack

Python ≥ 3.13

Django 5.2.x, Django REST Framework

SimpleJWT (JWT auth)

drf‑spectacular (+ sidecar assets) for OpenAPI/Swagger

PostgreSQL (psycopg2‑binary)

django‑cors‑headers


⚙️ Setup & Run

1) Environment

Create .env in project root:

SECRET_KEY=n4k&7*ocsaqti)p14%*hy@3g&qzn10ksizcsemvygr$1l!)sbe
DB_NAME=football_club
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432
ALLOWED_HOSTS=127.0.0.1,localhost
EMAIL_HOST_USER=email
EMAIL_HOST_PASSWORD=passs


2) Install & migrate

python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
# source venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser --email admin@example.com
python manage.py runserver