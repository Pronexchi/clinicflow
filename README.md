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

O comando `seed_demo` cria usuários, 25 pacientes, 3 profissionais com horários e consultas dos próximos dias (senha dos usuários: `clinicflow123`).
Ele só roda com `DJANGO_DEBUG=1`.

| Usuário    | Perfil                | O que pode fazer em pacientes   |
|------------|-----------------------|---------------------------------|
| `recepcao` | Recepcionista         | listar, cadastrar e editar      |
| `medico`   | Profissional de saúde | somente consultar (vê a própria agenda, ligada ao Dr. Marcos Almeida) |
| *(o seu superusuário)* | Administrador | tudo, incluindo remover |

## API

| Método | Rota | Descrição | Perfis |
|--------|------|-----------|--------|
| POST | `/api/auth/token/` | Login JWT (devolve `access`, `refresh` e `user`) | público |
| POST | `/api/auth/token/refresh/` | Renova o `access` | público |
| GET | `/api/auth/me/` | Usuário autenticado | todos |
| GET/POST/PATCH/DELETE | `/api/users/` | Gestão de usuários e perfis | admin |
| GET | `/api/patients/?search=&page=&page_size=&ordering=` | Lista com busca e paginação | todos |
| POST/PATCH | `/api/patients/` | Cadastra e edita pacientes | recepcionista, admin |
| DELETE | `/api/patients/{id}/` | Remoção lógica | admin |

| GET | `/api/professionals/` | Lista profissionais (busca por nome ou especialidade) | todos |
| POST/PATCH/DELETE | `/api/professionals/` | Gestão de profissionais | admin |
| GET | `/api/professionals/{id}/slots/?date=AAAA-MM-DD` | Horários livres do dia | todos |
| GET/POST/PATCH/DELETE | `/api/working-hours/?professional=` | Horários de atendimento por dia da semana | leitura: todos · escrita: admin |
| GET | `/api/appointments/?professional=&patient=&date=&date_from=&date_to=&status=` | Consultas (o profissional vê só as próprias) | todos |
| POST | `/api/appointments/` | Agenda uma consulta | recepcionista, admin |
| POST | `/api/appointments/{id}/reschedule/` | Remarca (`{"start": ...}`) | recepcionista, admin |
| POST | `/api/appointments/{id}/cancel/` | Cancela (`{"reason": ...}`, opcional) | recepcionista, admin |

A busca de pacientes aceita nome, CPF (com ou sem máscara), telefone e e-mail.

### Regras da agenda

- A consulta dura o tempo definido no profissional (`slot_minutes`); o fim é calculado pelo servidor.
- O horário precisa estar **no futuro**, dentro de uma janela de atendimento do profissional e alinhado à grade de consultas.
- **Conflito de horário:** o mesmo profissional não atende duas consultas ao mesmo tempo, e o mesmo paciente não pode estar em duas consultas simultâneas. Consultas canceladas liberam o horário.
- A reserva trava a linha do profissional dentro de uma transação (`select_for_update`), então duas reservas simultâneas não passam pela checagem de conflito ao mesmo tempo.
- Datas e horas são tratadas no fuso `America/Fortaleza`.

Profissionais e horários de atendimento são cadastrados pelo painel `/admin/` (ou pela API) nesta fase.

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
- [x] Fase 3: agenda e agendamentos com validação de conflito
- [ ] Fase 4: prontuário (MongoDB) e cache de horários (Redis)
- [ ] Fase 5: auditoria, README com prints e deploy
