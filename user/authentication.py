# user/authentication.py
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed

class VersionedJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        token_tv = validated_token.get('tv')
        if token_tv is None:
            raise AuthenticationFailed('Invalid token (no version).', code='token_no_version')
        if token_tv != user.token_version:
            raise AuthenticationFailed('Session expired. Please log in again.', code='token_version_mismatch')
        return user
