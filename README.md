# Scheduled Equipment Event Monitoring API

## 1. Project Overview

The Scheduled Equipment Event Monitoring API is a backend application built using FastAPI, SQLAlchemy, SQLite, Celery, and Redis.

It periodically collects equipment events from a simulator, processes CSV snapshots, matches event codes against configured rules, and stores matching events with their severity.

The application supports scheduled monitoring tasks, execution history, event filtering, and asynchronous processing.

## 2. Technology Stack

- **Python 3.11**
- **FastAPI** – REST API framework
- **SQLAlchemy 2.x** – ORM and database operations
- **SQLite** – Persistent database
- **Celery** – Background task processing
- **Redis** – Celery broker and result backend
- **Docker and Docker Compose** – Containerization
- **Pytest** – Automated testing

## 3. Project Structure

```text
equipment-event-monitoring/
│
├── app/
│   ├── models/
│   ├── routers/
│   ├── schemas/
│   ├── services/
│   ├── simulator/
│   ├── workers/
│   ├── celery_app.py
│   ├── database.py
│   └── main.py
│
├── tests/
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## 4. Prerequisites

Install the following:

- Python 3.11
- Docker Desktop
- Git
- Postman or a web browser for API testing

## 5. Environment Configuration

The `.env.example` file documents the application configuration:

```env
DATABASE_URL=sqlite:///./equipment_monitoring.db
REDIS_URL=redis://localhost:6379/0
SIMULATOR_BASE_URL=http://127.0.0.1:8000
```

Docker Compose supplies container-specific environment variables automatically.

## 6. Run Using Docker Compose

Build the Docker images:

```bash
docker compose build
```

Start all services:

```bash
docker compose up -d
```

Check running containers:

```bash
docker compose ps
```

The application runs with four services:

| Service | Responsibility |
|---|---|
| API | FastAPI application and simulator |
| Redis | Message broker and result backend |
| Worker | Asynchronous equipment event processing |
| Beat | Periodic task scheduling |

Access the API:

```text
http://localhost:8000
```

Swagger documentation:

```text
http://localhost:8000/docs
```

Health endpoint:

```text
http://localhost:8000/health
```

View service logs:

```bash
docker compose logs -f
```

Stop services:

```bash
docker compose down
```

The named Docker volume preserves database data when containers are stopped and removed.

## 7. Main Functionalities

### 7.1 Equipment Simulator

The simulator generates events for:

- ETCH-001
- ETCH-002

Events are generated continuously at a configured interval.

The simulator supports:

- Downloading event snapshots.
- Maintaining independent cursors for each machine.
- Returning up to 500 records per snapshot.
- Generating immutable CSV snapshots.
- Returning HTTP 204 when no new records are available.

### 7.2 Event Code Management

Event codes define which equipment events should be stored.

Supported operations include:

- Register an event code.
- List active event codes.
- Soft-delete an event code.
- Re-register a previously deleted event code.

Severity levels:

- INFO
- WARNING
- CRITICAL

Event codes are normalized to uppercase, and duplicate active registrations are rejected.

### 7.3 Scheduled Monitoring Tasks

Tasks define when and how frequently a machine should be monitored.

Each task includes:

- Machine ID
- Start time
- Stop time
- Interval in minutes
- Current processing cursor
- Task status

Supported operations include:

- Create a task.
- List tasks.
- Retrieve task details.
- Pause and resume tasks.
- Soft-delete tasks.
- Retrieve execution history.

Task scheduling is anchored to the configured start time.

### 7.4 Asynchronous Processing

Celery workers process equipment events asynchronously.

Processing workflow:

1. Celery Beat periodically checks for due tasks.
2. The scheduler dispatches eligible tasks to Celery.
3. The worker requests a CSV snapshot from the simulator.
4. The worker downloads and validates the CSV.
5. Active event-code rules are loaded.
6. Matching events are stored with their configured severity.
7. The task cursor is advanced after successful processing.
8. Execution history is recorded.

If processing fails, the task cursor is not advanced.

### 7.5 Events API

The Events API supports filtering by:

- Machine ID
- Event code
- Severity
- Start time
- End time
- Page number
- Page size

Results are sorted by timestamp in descending order, with ID as a secondary ordering field.

Pagination returns the total matching event count before pagination.

## 8. API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/v1/simulator/download` | Download simulator snapshot |
| GET | `/v1/simulator/files/{file_name}` | Retrieve CSV snapshot |
| POST | `/v1/event-codes` | Register event code |
| GET | `/v1/event-codes` | List active event codes |
| DELETE | `/v1/event-codes/{id}` | Soft-delete event code |
| POST | `/v1/tasks` | Create monitoring task |
| GET | `/v1/tasks` | List monitoring tasks |
| GET | `/v1/tasks/{task_id}` | Retrieve task |
| PATCH | `/v1/tasks/{task_id}/pause` | Pause task |
| PATCH | `/v1/tasks/{task_id}/resume` | Resume task |
| DELETE | `/v1/tasks/{task_id}` | Soft-delete task |
| GET | `/v1/tasks/{task_id}/executions` | Retrieve execution history |
| GET | `/v1/events` | Retrieve filtered events |

Use Swagger UI at `/docs` for request schemas and interactive API testing.

## 9. Database Design

The application uses SQLAlchemy models for:

- Tasks
- Event codes
- Events
- Executions
- Simulator events
- Simulator snapshots

Important database considerations:

- Unique machine and cursor combinations prevent duplicate event records.
- Active event-code registrations are unique.
- Event severity is copied when an event is processed.
- Task cursors advance only after successful processing.
- Deleted event codes and tasks are soft-deleted.

Database tables are initialized when the application starts.

## 10. Automated Testing

The project uses Pytest.

Run the complete test suite:

```bash
pytest -v
```

The test suite covers:

- Simulator functionality
- Event-code management
- Task validation and lifecycle
- Scheduling and dispatch
- Background event processing
- Cursor management
- Event filtering and pagination
- Failure handling

## 11. Verified End-to-End Execution

During Docker-based testing, the following workflow was verified:

- Task creation for ETCH-001.
- Automatic scheduling through Celery Beat.
- CSV download from the simulator.
- CSV validation and processing.
- Matching event-code detection.
- Event persistence.
- Execution history creation.
- Recurring execution with cursor progression.

Example execution results:

| Metric | First execution | Second execution |
|---|---:|---:|
| Status | SUCCESS | SUCCESS |
| Records downloaded | 293 | 20 |
| Matching events stored | 84 | 4 |
| Start cursor | 1 | 294 |
| End cursor | 293 | 313 |

## 12. Assumptions and Limitations

- SQLite is used as the persistent database.
- The simulator runs inside the API service.
- The simulator generates events continuously for the configured machines.
- Docker Compose uses a shared named volume for database persistence.
- The simulator is intended to run as a single API instance.
- Production deployment would benefit from stronger distributed task claiming and transactional message dispatch.
- Authentication and authorization are outside the current assignment scope.

## 13. Possible Future Improvements

- PostgreSQL support for production workloads.
- Authentication and role-based access control.
- Improved distributed task locking.
- Transactional outbox for reliable Celery dispatch.
- Monitoring, structured logging, and metrics.
- Additional integration tests.

## 14. AI Assistance Disclosure

AI assistance was used during development for technical explanations, debugging support, implementation guidance, test-case review, and documentation preparation. The implementation and final submission should be reviewed and understood by the developer.

---

**Project:** Scheduled Equipment Event Monitoring API  
**Framework:** FastAPI  
**Language:** Python 3.11
