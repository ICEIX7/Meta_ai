from app.planner.models import Plan, Task


class DependencyScheduler:

    def schedule(
        self,
        plan: Plan,
    ) -> list[Task]:

        completed: set[int] = set()

        pending = plan.tasks.copy()

        ordered: list[Task] = []

        while pending:

            progress = False

            for task in pending[:]:

                if all(dep in completed for dep in task.depends_on):

                    ordered.append(task)

                    completed.add(task.id)

                    pending.remove(task)

                    progress = True

            if not progress:

                raise ValueError("Circular dependency detected.")

        return ordered
    
    def group(
        self,
        plan: Plan,
    ) -> list[list[Task]]:

        remaining = {task.id: task for task in plan.tasks}

        completed: set[int] = set()

        groups: list[list[Task]] = []

        while remaining:

            current: list[Task] = []

            for task in list(remaining.values()):

                if all(dep in completed for dep in task.depends_on):

                    current.append(task)

            if not current:

                raise ValueError("Circular dependency detected")

            groups.append(current)

            for task in current:

                completed.add(task.id)

                remaining.pop(task.id)

        return groups
