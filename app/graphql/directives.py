"""Schema directives for GraphQL field-level authorization."""

from ariadne import SchemaDirectiveVisitor
from graphql import GraphQLError, default_field_resolver


class IsAuthenticatedDirective(SchemaDirectiveVisitor):
    """Require an authenticated user in GraphQL context."""

    def visit_field_definition(self, field, object_type):
        original_resolver = field.resolve or default_field_resolver

        def resolve_authenticated(obj, info, **kwargs):
            if info.context.get("user") is None:
                raise GraphQLError("Authentication required")
            return original_resolver(obj, info, **kwargs)

        field.resolve = resolve_authenticated
        return field


class IsAdminDirective(SchemaDirectiveVisitor):
    """Require an authenticated administrator in GraphQL context."""

    def visit_field_definition(self, field, object_type):
        original_resolver = field.resolve or default_field_resolver

        def resolve_admin(obj, info, **kwargs):
            user = info.context.get("user")
            if user is None:
                raise GraphQLError("Authentication required")
            if not user.is_admin:
                raise GraphQLError("Admin only")
            return original_resolver(obj, info, **kwargs)

        field.resolve = resolve_admin
        return field
