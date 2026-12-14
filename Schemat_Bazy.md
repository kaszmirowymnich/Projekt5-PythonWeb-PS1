```mermaid
erDiagram
    ROLE {
        int role_id PK
        string role_name UK
    }

    USER {
        int user_id PK
        string email UK
        string password_hash
        string display_name UK
        int role_id FK
    }

    STATUS {
        int status_id PK
        string status_name UK
    }

    RECIPE {
        int recipe_id PK
        int owner_id FK
        int status_id FK
        string name
        string description
        int preparation_time
        int servings_number
    }

    RECIPE_STEP {
        int step_id PK
        int recipe_id FK
        int step_number
        string description
    }

    MEAL_TYPE {
        int meal_type_id PK
        string meal_type_name UK
    }

    RECIPE_MEAL_TYPE {
        int recipe_id PK, FK
        int meal_type_id PK, FK
    }

    TAG {
        int tag_id PK
        string tag_name UK
    }

    RECIPE_TAG {
        int recipe_id PK, FK
        int tag_id PK, FK
    }

    INGREDIENT {
        int ingredient_id PK
        string ingredient_name UK
        string unit
        decimal kcal_per_100g
        string kcal_source
    }

    RECIPE_INGREDIENT {
        int recipe_id PK, FK
        int ingredient_id PK, FK
        decimal quantity
        string unit
    }

    PANTRY {
        int user_id PK, FK
        int ingredient_id PK, FK
        decimal quantity
        string unit
    }

    RATING {
        int user_id PK, FK
        int recipe_id PK, FK
        int value
    }

    FAVOURITES {
        int user_id PK, FK
        int recipe_id PK, FK
    }

    DAILY_PLAN {
        int daily_plan_id PK
        int user_id FK
        date date
        int daily_kcal_limit
    }

    MEAL_PLANNER {
        int planner_id PK
        int daily_plan_id FK
        int recipe_id FK
        int meal_type_id FK
        int servings
    }

    SHOPPING_LIST {
        int shopping_id PK
        int user_id FK
        int ingredient_id FK
        boolean is_purchased
        decimal quantity
        string unit
    }

    ROLE ||--o{ USER : " "
    USER ||--o{ RECIPE : " "
    STATUS ||--o{ RECIPE : " "
    RECIPE ||--o{ RECIPE_STEP : " "
    RECIPE ||--o{ RECIPE_MEAL_TYPE : " "
    MEAL_TYPE ||--o{ RECIPE_MEAL_TYPE : " "
    RECIPE ||--o{ RECIPE_TAG : " "
    TAG ||--o{ RECIPE_TAG : " "
    RECIPE ||--o{ RECIPE_INGREDIENT : " "
    INGREDIENT ||--o{ RECIPE_INGREDIENT : " "
    USER ||--o{ PANTRY : " "
    INGREDIENT ||--o{ PANTRY : " "
    USER ||--o{ RATING : " "
    RECIPE ||--o{ RATING : " "
    USER ||--o{ FAVOURITES : " "
    RECIPE ||--o{ FAVOURITES : " "
    USER ||--o{ DAILY_PLAN : " "
    DAILY_PLAN ||--o{ MEAL_PLANNER : " "
    RECIPE ||--o{ MEAL_PLANNER : " "
    MEAL_TYPE ||--o{ MEAL_PLANNER : " "
    USER ||--o{ SHOPPING_LIST : " "
    INGREDIENT ||--o{ SHOPPING_LIST : " "
```
