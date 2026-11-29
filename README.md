# ClinicFlow

Sistema de agendamento de consultas com prontuário simplificado.

**Stack:** Python, Django, DRF (JWT) · Next.js, React, TypeScript · PostgreSQL, Redis, MongoDB · Docker Compose · GitHub Actions

## Como rodar

```bash
cp .env.example .env
docker compose up --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
```

- Frontend: http://localhost:3000
- API: http://localhost:8000/api/health/
- Docs (Swagger): http://localhost:8000/api/docs/

## Testes

```bash
docker compose exec backend pytest
```

## Roadmap

- [x] Fase 1: fundação (Docker Compose, Django, Next.js, CI)
- [ ] Fase 2: autenticação, perfis e CRUD de pacientes
- [ ] Fase 3: agenda e agendamentos com validação de conflito
- [ ] Fase 4: prontuário (MongoDB) e cache de horários (Redis)
- [ ] Fase 5: auditoria, README com prints e deploy
