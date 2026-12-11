# Volunteer Opportunity Board: ERD

```mermaid
erDiagram
    users ||--o{ opportunities : "organizes (organizer_id)"
    users ||--o{ applications : "submits (student_id)"
    opportunities ||--o{ applications : "receives (opportunity_id)"

    users {
        integer id PK
        varchar(50) username
        varchar(255) email UK
        varchar(255) password_hash
        varchar(20) role "student or organizer"
        timestamptz created_at
    }
    opportunities {
        integer id PK
        varchar(200) title
        text description
        varchar(100) category
        varchar(200) location
        integer organizer_id FK
        timestamptz created_at
        timestamptz updated_at
    }
    applications {
        integer id PK
        integer student_id FK
        integer opportunity_id FK
        varchar(20) status "pending, approved, rejected, completed"
        timestamptz applied_at
        timestamptz completed_at "nullable"
    }
```
