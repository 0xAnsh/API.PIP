# API Performance Intelligence Platform

A production-grade backend monitoring and analytics system that ingests API logs, aggregates metrics, detects anomalies, and exposes analytics APIs. Built as a mini version of Datadog/NewRelic with a backend-focused approach.

## 🎯 Features

- **Real-time Log Ingestion** - REST API for structured log ingestion with validation and rate limiting
- **Time-Series Metrics Aggregation** - 1-minute granularity aggregation using Celery
- **Anomaly Detection** - Automatic detection based on response time and error rate thresholds
- **Analytics APIs** - RESTful APIs with filtering, pagination, and caching
- **Data Retention** - Automated cleanup of old logs
- **Idempotency Support** - Prevents duplicate log entries
- **Health Monitoring** - Health check endpoint for load balancers
- **Production-Ready** - Docker, Gunicorn, Nginx, comprehensive logging

## 🏗️ Architecture

```
┌─────────────┐
│   Clients   │
└──────┬──────┘
       │
       ▼
  ┌─────────┐
  │  Nginx  │
  └────┬────┘
       │
       ▼
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   Django     │────▶│  PostgreSQL  │     │    Redis     │
│   (Gunicorn) │     │              │     │              │
└──────────────┘     └──────────────┘     └──────┬───────┘
                                                  │
                                                  ▼
                                           ┌─────────────┐
                                           │   Celery    │
                                           │   Workers   │
                                           └─────────────┘
```

## 🛠️ Tech Stack

| Component | Technology | Version |
|-----------|-----------|---------|
| **Backend Framework** | Django + DRF | 4.2+ |
| **Database** | PostgreSQL | 15 |
| **Task Queue** | Celery | 5.3+ |
| **Message Broker** | Redis | 7 |
| **Web Server** | Gunicorn | 21.2+ |
| **Reverse Proxy** | Nginx | Alpine |
| **Containerization** | Docker + Compose | 20.10+ |
| **Python** | Python | 3.11+ |

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Docker & Docker Compose
- Git

### 1. Clone Repository

```bash
git clone <repository-url>
cd api_monitor
```

### 2. Environment Setup

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your configuration
nano .env
```

### 3. Run with Docker (Recommended)

```bash
# Build and start all services
docker-compose up --build

# Run migrations
docker-compose exec web python manage.py migrate

# Create superuser (optional)
docker-compose exec web python manage.py createsuperuser

# Access the application
# API: http://localhost:8000
# Admin: http://localhost:8000/admin
# Health: http://localhost:8000/health/
```

### 4. Verify Installation

```bash
# Check health
curl http://localhost:8000/health/

# Expected response:
# {
#   "status": "healthy",
#   "timestamp": "2026-02-10T10:30:00Z",
#   "checks": {
#     "database": "ok",
#     "redis": "ok",
#     "aggregation": "ok"
#   }
# }
```

## 💻 Local Development (Without Docker)

### 1. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Start PostgreSQL and Redis

```bash
# Using Docker for databases only
docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:15
docker run -d -p 6379:6379 redis:7-alpine
```

### 4. Run Migrations

```bash
python manage.py migrate
```

### 5. Start Services

```bash
# Terminal 1: Django development server
python manage.py runserver

# Terminal 2: Celery worker
celery -A config worker -l info

# Terminal 3: Celery beat (scheduler)
celery -A config beat -l info
```

## 📊 API Endpoints

### Log Ingestion

**POST** `/api/logs/`

Ingest API request/response logs.

```bash
curl -X POST http://localhost:8000/api/logs/ \
  -H "Content-Type: application/json" \
  -d '{
    "service_name": "user-service",
    "endpoint": "/api/users",
    "method": "GET",
    "status_code": 200,
    "response_time": 145.5,
    "timestamp": "2026-02-10T10:30:00Z",
    "error_message": null
  }'
```

**Response:**
```json
{
  "status": "success",
  "message": "Log ingested",
  "log_id": 123
}
```

### Metrics

**GET** `/api/metrics/`

Query aggregated metrics with filtering.

```bash
# Get metrics for specific endpoint
curl "http://localhost:8000/api/metrics/?endpoint=/api/users"

# Filter by date range
curl "http://localhost:8000/api/metrics/?start_date=2026-02-10T00:00:00Z&end_date=2026-02-10T23:59:59Z"

# Filter by service
curl "http://localhost:8000/api/metrics/?service_name=user-service"
```

**Response:**
```json
{
  "count": 100,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "service_name": "user-service",
      "endpoint": "/api/users",
      "minute_bucket": "2026-02-10T10:30:00Z",
      "request_count": 150,
      "avg_response_time": 145.5,
      "p95_response_time": 250.0,
      "error_rate": 2.5,
      "is_anomaly": false
    }
  ]
}
```

### Anomalies

**GET** `/api/metrics/anomalies/`

Get detected anomalies.

```bash
curl "http://localhost:8000/api/metrics/anomalies/"
```

### Health Check

**GET** `/health/`

Check system health.

```bash
curl http://localhost:8000/health/
```

## 🧪 Testing

### Run Unit Tests

```bash
# All tests
python manage.py test

# Specific app
python manage.py test logs
python manage.py test metrics

# With coverage
coverage run --source='.' manage.py test
coverage report
coverage html  # Generate HTML report
```

### Using Pytest

```bash
# All tests
pytest

# With coverage
pytest --cov=. --cov-report=html

# Specific test file
pytest logs/tests/test_models.py
```

## 📈 Load Testing

### Generate Sample Logs

```bash
# Start log generator
python scripts/generate_logs.py
```

### Run Load Tests with Locust

```bash
# Install Locust
pip install locust

# Run load test (web UI)
locust -f locustfile.py --host http://localhost:8000

# Open browser: http://localhost:8089
# Configure users and spawn rate

# Run headless
locust -f locustfile.py --users 200 --spawn-rate 20 --run-time 10m --host http://localhost:8000 --headless --csv=results
```

### Analyze Results

```bash
python analyze_results.py
```

## 🐳 Docker Commands

### Build and Start

```bash
# Build images
docker-compose build

# Start services
docker-compose up

# Start in background
docker-compose up -d

# View logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f web
docker-compose logs -f celery
```

### Database Operations

```bash
# Run migrations
docker-compose exec web python manage.py migrate

# Create superuser
docker-compose exec web python manage.py createsuperuser

# Django shell
docker-compose exec web python manage.py shell

# Database shell
docker-compose exec web python manage.py dbshell
```

### Celery Operations

```bash
# Check active tasks
docker-compose exec celery celery -A config inspect active

# Check scheduled tasks
docker-compose exec celery celery -A config inspect scheduled

# Purge queue
docker-compose exec celery celery -A config purge
```

### Stop and Clean

```bash
# Stop services
docker-compose down

# Stop and remove volumes
docker-compose down -v

# Remove all containers and images
docker-compose down --rmi all -v
```

## 🔧 Configuration

### Environment Variables

See `.env.example` for all available configuration options.

Key variables:
- `DEBUG` - Enable/disable debug mode
- `SECRET_KEY` - Django secret key
- `DATABASE_URL` - PostgreSQL connection string
- `REDIS_URL` - Redis connection string
- `LOG_RETENTION_DAYS` - Data retention period (default: 30)

### Rate Limiting

Configure in `.env`:
```bash
THROTTLE_ANON_RATE=100/minute
THROTTLE_USER_RATE=1000/minute
```

### Data Retention

Cleanup task runs daily at 2 AM. Configure retention period:
```bash
LOG_RETENTION_DAYS=30  # Keep logs for 30 days
```

## 📝 Logging

Logs are written to:
- **Console**: All services (stdout)
- **File**: `/var/log/django/api_monitor.log` (production)
- **Format**: JSON (structured logging)

View logs:
```bash
# Docker
docker-compose logs -f web

# Local
tail -f logs/api_monitor.log
```

## 🔍 Monitoring

### Metrics to Track

- Log ingestion rate
- Aggregation task duration
- Cache hit rate
- Database query time
- Celery queue length
- Error rate

### Observability

- **Health Check**: `GET /health/`
- **Celery Flower** (optional): Monitor Celery tasks
- **Django Debug Toolbar** (development): SQL query analysis

## 🚨 Troubleshooting

### Services Not Starting

```bash
# Check service status
docker-compose ps

# View logs
docker-compose logs

# Restart specific service
docker-compose restart web
```

### Database Connection Issues

```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Test connection
docker-compose exec web python manage.py dbshell
```

### Celery Tasks Not Running

```bash
# Check Celery worker status
docker-compose logs celery

# Check Celery beat status
docker-compose logs celery-beat

# Inspect active tasks
docker-compose exec celery celery -A config inspect active
```

### High Memory Usage

```bash
# Check container stats
docker stats

# Restart services
docker-compose restart
```

## 📈 Scaling

### Horizontal Scaling

**Django Application:**
```bash
# Scale web workers
docker-compose up --scale web=3
```

**Celery Workers:**
```bash
# Scale Celery workers
docker-compose up --scale celery=3
```

### Vertical Scaling

Increase resources in `docker-compose.yml`:
```yaml
services:
  web:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G
```

### Database Optimization

- Add read replicas for analytics queries
- Use PgBouncer for connection pooling
- Implement table partitioning for large datasets

See `implementation_plan.md` for advanced optimization strategies.

## 📚 Documentation

- **Implementation Plan**: `implementation_plan.md` - Detailed technical design
- **Architecture Improvements**: `architecture_improvements.md` - Optimization details
- **Technical Corrections**: `technical_corrections.md` - Bug fixes and improvements
- **Requirements Checklist**: `requirements_checklist.md` - Complete requirements list

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `pytest`
5. Submit a pull request

## 📄 License

[Your License Here]

## 👥 Authors

[Your Name/Team]

## 🙏 Acknowledgments

Built as a production-grade monitoring system inspired by Datadog and NewRelic.

---

**Need Help?** Check the troubleshooting section or open an issue.
