# AGENTS.md - Centurion Django Project Guidelines

## Project Overview
This is a Django 6.0.1 project named "centurion" with additional dependencies including Django REST Framework, OpenAI, and LanceDB. The project follows standard Django conventions with Python 3.13+.

## Key Dependencies
- django>=6.0.1 (Core framework)
- djangorestframework>=3.15.0 (API framework)
- python-dotenv>=1.0.0 (Environment variables)
- agno>=2.4.2 (AI/ML framework)
- openai>=2.15.0 (OpenAI API)
- lancedb>=0.27.0 (Vector database)
- python-docx>=1.2.0 (Document processing)

## Development Commands

### Running the Server
```bash
python manage.py runserver          # Development server (default: 8000)
python manage.py runserver 8080     # Custom port
python manage.py runserver 0.0.0.0:8000  # Accessible externally
```

### Database Operations
```bash
python manage.py makemigrations     # Create new migrations
python manage.py migrate            # Apply pending migrations
python manage.py migrate --plan     # Preview migrations without applying
python manage.py showmigrations     # List applied/unapplied migrations
python manage.py sqlmigrate <app> <migration>  # Show SQL for migration
```

### Managing Django Apps
```bash
python manage.py startapp <app_name>  # Create new app (creates app_name/ directory)
```

### Testing
```bash
python manage.py test                    # Run all tests
python manage.py test <app_name>         # Run tests for specific app
python manage.py test <app_name>.tests   # Run tests in specific module
python manage.py test <app_name>.tests.<TestClass>  # Run specific test class
python manage.py test <app_name>.tests.<TestClass>.<test_method>  # Run single test
python manage.py test --verbosity=2      # Detailed output
python manage.py test --keepdb           # Reuse database between test runs
```

### Code Quality & Tools
```bash
# Recommended tools (add to requirements.txt):
# black>=23.0.0, isort>=5.12.0, flake8>=6.0.0, mypy>=1.0.0
# black .; isort .; flake8 .; mypy .
```

### Static Files
```bash
python manage.py collectstatic --noinput
```

### Shell & Utils
```bash
python manage.py shell  # Interactive Django shell
python manage.py makemessages -l zh && python manage.py compilemessages
```

## Code Style Guidelines

### Python Style (PEP 8)
- Use 4 spaces for indentation (no tabs)
- Maximum line length: 120 characters
- Use blank lines to separate functions, classes, and logical sections
- Use lowercase with underscores for variable/function names: `my_variable`, `get_user_data()`
- Use CapWords for class names: `UserProfile`, `OrderViewSet`

### Imports
```python
# Standard library imports
import os
import sys
from pathlib import Path

# Third-party imports
from django.db import models
from rest_framework import serializers

# Django imports (prefer absolute imports)
from django.conf import settings
from django.urls import path, include

# Local imports
from .models import User
from .serializers import UserSerializer
```

### Django Model Conventions
```python
class MyModel(models.Model):
    name = models.CharField(max_length=100, db_index=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'My Models'
    
    def __str__(self):
        return self.name
```

### Django REST Framework Conventions
```python
class MyModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = MyModel
        fields = '__all__'
        read_only_fields = ['id', 'created_at']

class MyModelViewSet(viewsets.ModelViewSet):
    queryset = MyModel.objects.all()
    serializer_class = MyModelSerializer
```

### View/URL Conventions
- Use function-based views for simple logic, class-based views for complex patterns
- Group related URLs with `app_name` in `urls.py` for namespacing
- Use descriptive URL names and path converters for type-safety

### Error Handling
- Use Django's built-in exception classes: `Http404`, `PermissionDenied`
- Handle validation errors in serializers with descriptive messages
- Use `try/except` blocks for external API calls with proper logging

### Testing Conventions
- Write tests in `tests.py` within each app directory
- Use `TestCase` for model/ORM tests, `APITestCase` for API tests
- Use descriptive test method names and follow AAA pattern

### Security Practices
- Never commit `SECRET_KEY` or database credentials to version control
- Use environment variables for sensitive configuration
- Validate all user inputs using Django forms or DRF serializers

### Environment & AI Integration
- Use `.env` file for local development (python-dotenv is installed)
- OpenAI API is available for AI functionality
- LanceDB provides vector database capabilities
- Agno framework is integrated for ML operations

## Agno Agent Development

### Core Agent Creation
```python
from agno.agent import Agent
from agno.models.openai import OpenAIChat

agent = Agent(
    name="MyAgent",
    model=OpenAIChat(id="gpt-4"),
    instructions=["You are a helpful assistant that specializes in..."],
    tools=[...],  # Add tools as needed
    memory=True,  # Enable conversation memory
    search_knowledge=True  # Enable agentic knowledge search
)

response = agent.run("Your query here")
```

### Multi-Agent Teams
```python
from agno.team import Team
from agno.tools.duckduckgo import DuckDuckGoTools

researcher = Agent(
    name="Researcher",
    role="Search and gather information",
    tools=[DuckDuckGoTools()]
)

writer = Agent(name="Writer", role="Create content based on research")

team = Team(
    members=[researcher, writer],
    instructions=["Collaborate to research and create comprehensive content"]
)
```

### Workflow Automation
```python
from agno.workflow import Workflow
from agno.workflow.step import Step
from agno.tools.workflow import WorkflowTools

workflow = Workflow(
    name="research-workflow",
    steps=[
        Step(name="research", agent=research_agent),
        Step(name="analysis", agent=analyst_agent),
        Step(name="report", agent=writer_agent),
    ],
)

orchestrator = Agent(
    model=OpenAIChat(id="gpt-4"),
    tools=[WorkflowTools(workflow=workflow)],
    instructions="Execute research workflow for user queries"
)
```

### Knowledge Integration
```python
from agno.knowledge.knowledge import Knowledge
from agno.vectordb.lancedb import LanceDb
from agno.tools.knowledge import KnowledgeTools
from agno.knowledge.embedder.openai import OpenAIEmbedder

knowledge = Knowledge(
    vector_db=LanceDb(
        uri="./lancedb",
        table_name="project_docs",
        embedder=OpenAIEmbedder(id="text-embedding-3-small"),
    ),
)

knowledge.load_documents("./docs/")
agent = Agent(
    model=OpenAIChat(id="gpt-4"),
    tools=[KnowledgeTools(knowledge=knowledge)],
    knowledge=knowledge,
    search_knowledge=True
)
```

### Agent Development Best Practices
- Single Responsibility: Each agent should have a clear, focused role
- Tool Integration: Equip agents with relevant tools for their domain
- Memory Management: Enable memory for conversational continuity
- Knowledge Base: Use vector databases for domain-specific knowledge
- Error Handling: Include proper error handling in agent workflows
- Testing: Test agents with various inputs and edge cases
- Monitoring: Enable debug mode during development for detailed logs

### Storage and Persistence
```python
from agno.db.sqlite import SqliteDb
from agno.storage.agent.sqlite import SqliteAgentStorage

agent = Agent(
    model=OpenAIChat(id="gpt-4"),
    storage=SqliteAgentStorage(table_name="agent_sessions", db_url="sqlite:///agent.db"),
    memory=True,
    read_chat_history=True
)
```

### Common Agent Patterns
1. Research Agent: Web search + knowledge tools + analysis
2. Content Creator: Research + writing + formatting
3. Data Analyst: Data tools + visualization + reporting
4. Customer Support: Knowledge base + conversation memory
5. Code Assistant: Code tools + documentation + debugging

## Project Structure
```
centurion/
├── centurion/          # Project settings (Django project root)
│   ├── __init__.py
│   ├── settings.py     # Main settings file
│   ├── urls.py         # Root URL configuration
│   ├── asgi.py         # ASGI config
│   └── wsgi.py         # WSGI config
├── manage.py           # Django management script
├── apps/               # Create custom Django apps here
├── agents/             # Create Agno based agents， knowledges, teams, workflows here
├── knowdges/           # knowledge base docs
├── static/             # Static files (CSS, JS, images)
├── templates/          # HTML templates
├── locale/             # Translation files
└── db.sqlite3          # SQLite database (development)
```

## Additional Notes
- Database: SQLite by default (configure DATABASES in settings.py for PostgreSQL/MySQL)
- Timezone: UTC by default (configure TIME_ZONE for local time)
- DEBUG mode is ON - disable in production settings
- Django REST Framework is included in requirements but not yet configured in INSTALLED_APPS
- Use `python manage.py startapp <app_name>` to create new apps in the `apps/` directory
- For AI features, OpenAI API key should be set via environment variables
- LanceDB can be used for vector storage and similarity search functionality