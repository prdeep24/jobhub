# JobHub: Recruitment & Job Portal

Live: https://jobs-project.pardeeplabs.com

## Features
- Job seeker accounts, PDF resume upload and application tracking
- Employer dashboard: post jobs, review applicants, move them through a hiring pipeline
- Admin approval for new companies
- JWT authentication, bcrypt password hashing, password reset

## Stack
FastAPI, SQLAlchemy 2, MariaDB, vanilla JavaScript, Nginx, systemd

## Run locally
1. Create a MariaDB database named `jobhub`
2. `cp .env.example .env` and edit it
3. `pip install -r requirements.txt`
4. `set -a; . ./.env; set +a`
5. `uvicorn app.main:app --reload`

## License
All rights reserved. See [LICENSE](LICENSE).
