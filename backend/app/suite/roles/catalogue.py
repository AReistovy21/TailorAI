"""The permission catalogue and the system roles created at startup."""

ADMIN_ROLE = "admin"

PERMISSIONS: dict[str, str] = {
    "users:manage": "Invite users and change their role, groups and active state",
    "roles:manage": "Create and edit roles and choose their permissions",
    "groups:manage": "Create, edit and delete custom groups and manage group members",
    "suites:read": "View benchmark suites and their results",
    "suites:run": "Run benchmark suites",
    "jobs:read": "Follow the progress of your own jobs",
    "quantizers:approve": (
        "Approve quantizer and engine plugins that passed the contract suite"
    ),
}

SYSTEM_ROLES: dict[str, tuple[str, ...]] = {
    ADMIN_ROLE: tuple(PERMISSIONS),
    "software_engineer": ("suites:read", "suites:run", "jobs:read"),
    "fdaie": ("suites:read", "suites:run", "jobs:read"),
    "stakeholder": ("suites:read",),
    "sistemista": ("suites:read", "quantizers:approve"),
}
