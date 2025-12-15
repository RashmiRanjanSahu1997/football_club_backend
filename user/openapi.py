# user/openapi.py  (or auth/openapi.py if you kept it there)
from drf_spectacular.extensions import OpenApiAuthenticationExtension

class VersionedJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = 'user.authentication.VersionedJWTAuthentication'  # or 'auth.authentication.VersionedJWTAuthentication'
    name = 'VersionedJWTAuth'
    match_subclasses = True

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
