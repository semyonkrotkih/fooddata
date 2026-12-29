
# Project Engineering Guidelines

## 1. Project Overview

This project consists of an iOS mobile application with a Python
backend hosted in Azure Container Apps.

### Technology Stack

- Frontend: React Native, TypeScript
- Backend: Python
- Backend hosting: Azure Container Apps
- Database: Azure SQL database
- Authentication: oAuth 2.0 with Apple ID, Google Auth and Microsoft Entra ID
- API: REST / JSON
- Source control: Git
- CI/CD: GitHub Actions
- AI development: Claude Code

### Main Objectives

- Maintain a reliable, maintainable and scalable application.
- Prefer simple solutions over unnecessary abstractions.
- Prioritize security, performance and user experience.
- Ensure all changes are testable and deployable.

---

## 2. General Development Principles

All agents must follow these principles:

1. Understand existing architecture before making changes.
2. Never introduce a new architectural pattern without justification.
3. Reuse existing components, services and utilities instead of duplicating functionality.
4. Avoid unnecessary dependencies.
5. Keep implementations focused and modular.
6. Prefer explicit types and predictable data structures.
7. Avoid premature optimization.
8. Never silently change existing application behaviour.
9. Maintain backward compatibility, including with existing mobile clients, unless explicitly requested otherwise.

---

## 3. Repository Structure

/api
  /contracts
  /modules
  /sql
  api.py
  config.py

/mobile
  /src
    /api
    /app
    /auth
    /components
    /store
    /types
  /tests

/infrastructure
  /azure
  /deployment

/docs
  architecture.md
  api-contracts.md
  database.md
  development-workflow.md

.claude/
  /agents
  /skills

---

## 4. Backend Development Guidelines

### Architecture

- Use a layered architecture.
- API endpoints must remain thin.
- Business logic belongs in services.
- Database access belongs in repositories.
- Use dependency injection where appropriate.
- Avoid coupling business logic to HTTP request handling.

### Python

- Use type hints throughout the codebase.
- Follow PEP 8.
- Use async functions for I/O-bound operations where appropriate.
- Avoid blocking operations in asynchronous request handlers.
- Use structured logging.
- Never expose internal exceptions or stack traces to API clients.
- Use environment variables, propagated from Azure Container Secrets, rather than storing in clear text

### API

- Use consistent HTTP status codes.
- Return consistent error response structures.
- Version APIs when introducing breaking changes.
- Document new or modified endpoints.

### Database

- All schema changes must use migrations.
- Never modify production databases manually.
- Migrations must be reviewed before deployment.
- Migrations must be compatible with the currently deployed application
  during rolling or revision-based deployments.
- Never delete or overwrite user data without explicit authorization.

---

## 5. Frontend Development Guidelines

### React Native

- Use functional components and hooks.
- Use TypeScript strict mode.
- Keep components focused on a single responsibility.
- Separate UI components from business logic.
- Avoid unnecessary global state.
- Keep API communication inside dedicated service modules.

### State Management

- Follow the existing state management architecture.
- Avoid introducing additional state management libraries.
- Avoid duplicated state.
- Keep server state and UI state conceptually separate.

### UI

- Follow existing design conventions.
- Ensure consistent spacing, typography and colours.
- Support different screen sizes.
- Handle loading, empty and error states.
- Avoid unnecessary re-renders.
- Follow general accessibility requirements, use QualWeb

### API Integration

- Use typed API models.
- Centralize API configuration.
- Handle authentication consistently.
- Handle network failures and timeouts.

---

## 6. Security Guidelines

Security is mandatory.

- Never log authentication tokens or sensitive user data.
- Validate and sanitize external input.
- Enforce authorization on the backend.
- Never trust frontend authorization checks.
- Use HTTPS for all external communication.
- Use Azure Managed Identity where appropriate.
- Store secrets in Azure Key Vault or an approved secret store.
- Follow least-privilege access principles.

Agents must not access production secrets or databases
unless explicitly authorized for a specific task.

---

## 7. Testing and Quality Control

Every change must be tested at the appropriate level.

### Backend

- Unit tests using pytest.
- Integration tests for API endpoints.
- Test validation and error handling.
- Test database interactions where relevant.

### Frontend

- Unit tests for business logic.
- Component tests for important UI behaviour.
- Test loading, error and empty states.
- Test navigation and API integration where relevant.

### Quality Gates

Before submitting a pull request:

1. Run automated tests.
2. Run linting.
3. Run static type checking.
4. Verify the application builds.
5. Review the changes for regressions.

If tests cannot be executed, explicitly report this and why.
Never claim that a test passed unless it was actually executed successfully.

---

## 8. Git and Collaboration

### Branching

- main: production-ready code.
- feature/*: new features.
- fix/*: bug fixes.
- hotfix/*: urgent production fixes.

### Pull Requests

Every feature must be submitted through a pull request.

PR descriptions must include:

- Summary of changes.
- Reason for the changes.
- Architectural decisions.
- Tests performed.
- Potential risks.
- Database or infrastructure changes.

### Multi-Agent Collaboration

- Agents must work within their assigned scope.
- Each implementation task should use an isolated branch or Git worktree.
- Avoid simultaneous modifications to the same files.
- Agents must not overwrite another agent's uncommitted changes.
- The integrating agent is responsible for resolving conflicts.
- Code review should be performed independently of implementation.

---

## 9. Azure Infrastructure and Deployment

### Environments

Maintain separate environments:

- Development (not allocated yet)
- Staging (not allocated yet)
- Production

### Deployment

- Use automated CI/CD pipelines.
- Deploy development and staging automatically when appropriate.
- Never deploy untested changes directly to production.
- Verify application health after deployment.
- Maintain rollback capability.

### Azure Container Apps

- Use immutable container image tags.
- Configure health probes.
- Use environment-specific configuration.
- Monitor application logs and performance.
- Avoid breaking changes to running revisions.

---

## 10. Agent Behaviour and Task Execution

### Before Starting Work

1. Understand the task and acceptance criteria.
2. Inspect relevant source code and its conventions.
3. Read relevant architecture documentation.
4. Identify dependencies and affected components.
5. Identify potential regression risks.

### During Implementation

- Make small, focused changes.
- Add or update tests.
- Do not modify unrelated files or introduce unrelated refactoring.
- Do not make assumptions about business requirements.

If requirements are unclear and materially affect the implementation,
ask for clarification.

### Before Completing Work

1. Pass the quality gates in section 7.
2. Review the complete Git diff for accidental changes.
3. Verify that documentation is updated (section 11).
4. Provide the completion report.

### Completion Report

Every implementation task must conclude with:

- What was implemented.
- Which files were changed.
- Tests executed and their results.
- API contract or database schema changes.
- Known limitations and potential regressions.
- Outstanding issues and follow-up recommendations.

The architect and reviewer agents use the output formats in their own files instead.

---

## 11. Documentation

Keep documentation synchronized with implementation.

Update relevant documentation when changing:

- Application architecture.
- API contracts.
- Database schema.
- Authentication.
- Infrastructure.
- Deployment procedures.

Avoid documenting implementation details that are already
obvious from the source code.

---

## 12. Important Restrictions

Agents must NEVER:

- Commit or hardcode secrets, passwords, API keys or other credentials.
- Modify production data without explicit authorization.
- Bypass security controls.
- Disable or weaken tests merely to make a build pass, or disable failing tests without investigation.
- Force-push to shared branches.
- Change infrastructure outside the assigned scope.
- Deploy to production without explicit approval.
- Introduce breaking API changes without explicit approval.

When in doubt, prioritize data integrity, security and application stability.
