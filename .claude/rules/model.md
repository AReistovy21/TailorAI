---
paths:
  - "backend/app/**/schemas.py"
  - "backend/app/**/models.py"
---

# Models and Schemas Rules

## Two shapes, two files

- `models.py`: SQLAlchemy models = how data is stored.
- `schemas.py`: Pydantic models = what the API accepts and returns.
- !IMPORTANT: never expose a SQLAlchemy model in a route, and never put API validation in `models.py`.

## Schema naming

| Purpose  | Name                | Example              |
|----------|---------------------|----------------------|
| Create   | `<Model>Create`     | `SizingSessionCreate`|
| Update   | `<Model>Update`     | `SizingSessionUpdate`|
| Response | `<Model>Read`       | `SizingSessionRead`  |

- `<Model>Update` has every field optional; the service applies only the fields that were sent (`model_dump(exclude_unset=True)`).
- Response schemas use `model_config = ConfigDict(from_attributes=True)` and are built with `<Model>Read.model_validate(row)`.
- Never include `owner_id`, password hashes, tokens or internal flags in a response schema unless the contract asks for it.

## Validation

- Constrain fields in the schema (`Field(min_length=..., ge=...)`, `EmailStr`, enums), not in the router.
- Enums are `StrEnum` shared by the model and the schema of the same feature.
- Extra fields are forbidden on request schemas (`extra="forbid"`).
- JSON fields are camelCase (see "APIs for the frontend" in `architettura.md`): use a shared base schema with `alias_generator=to_camel` and `populate_by_name=True`; Python attributes stay snake_case.
