# docker/

Infrastructure support files consumed by `../docker-compose.yml`.

- `postgres/init.sql` — first-boot database initialization (enables the
  `pgvector` extension). Mounted into the Postgres container's
  `/docker-entrypoint-initdb.d`.

The service Dockerfiles themselves live with their apps (`backend/Dockerfile`,
`frontend/Dockerfile`).
