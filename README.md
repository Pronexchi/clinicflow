# ClinicFlow

Sistema de agendamento de consultas com prontuário simplificado.

**Stack:** Python, Django, DRF (JWT) · Next.js, React, TypeScript · PostgreSQL, Redis · Docker Compose · GitHub Actions

> O MongoDB entra na Fase 4, para as evoluções do prontuário.

## Pré-requisitos

- Docker Desktop (ou Podman) com Docker Compose
- Git

## Como rodar

```bash
cp .env.example .env
docker compose up --build
```

Em outro terminal:

```bash
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py seed_demo   # dados fictícios (só em desenvolvimento)
```

No Windows (PowerShell), use `Copy-Item .env.example .env` no lugar do `cp`.

- Frontend: http://localhost:3000
- API (health check): http://localhost:8000/api/health/
- Docs (Swagger): http://localhost:8000/api/docs/
- Admin do Django: http://localhost:8000/admin/

### Usuários de demonstração

O comando `seed_demo` cria usuários e 25 pacientes fictícios (senha dos usuários: `clinicflow123`).
Ele só roda com `DJANGO_DEBUG=1`.

| Usuário    | Perfil                | O que pode fazer em pacientes   |
|------------|-----------------------|---------------------------------|
| `recepcao` | Recepcionista         | listar, cadastrar e editar      |
| `medico`   | Profissional de saúde | somente consultar               |
| *(o seu superusuário)* | Administrador | tudo, incluindo remover |

## API (Fase 2)

| Método | Rota | Descrição | Perfis |
|--------|------|-----------|--------|
| POST | `/api/auth/token/` | Login JWT (devolve `access`, `refresh` e `user`) | público |
| POST | `/api/auth/token/refresh/` | Renova o `access` | público |
| GET | `/api/auth/me/` | Usuário autenticado | todos |
| GET/POST/PATCH/DELETE | `/api/users/` | Gestão de usuários e perfis | admin |
| GET | `/api/patients/?search=&page=&page_size=&ordering=` | Lista com busca e paginação | todos |
| POST/PATCH | `/api/patients/` | Cadastra e edita pacientes | recepcionista, admin |
| DELETE | `/api/patients/{id}/` | Remoção lógica | admin |

A busca aceita nome, CPF (com ou sem máscara), telefone e e-mail.

## Decisões de projeto

- **Usuário customizado** (`AbstractUser` + campo `role`), definido desde o início para evitar migrações dolorosas depois.
- **CPF** validado pelos dígitos verificadores e guardado só com números; aceita máscara na entrada.
- **Remoção lógica** de pacientes (`is_active`): em dados de saúde, apagar de verdade dificulta rastreabilidade e auditoria (LGPD).
- **Permissões por perfil** no backend (o frontend apenas esconde botões; quem manda é a API).
- **JWT no `localStorage`**: simples para um projeto de estudo. Em produção, o ideal é cookie `httpOnly` para reduzir o risco de XSS.

## Testes

```bash
docker compose exec backend pytest
```

## Roadmap

- [x] Fase 1: fundação (Docker Compose, Django, Next.js, CI)
- [x] Fase 2: autenticação, perfis e CRUD de pacientes
- [ ] Fase 3: agenda e agendamentos com validação de conflito
- [ ] Fase 4: prontuário (MongoDB) e cache de horários (Redis)
- [ ] Fase 5: auditoria, README com prints e deploy
