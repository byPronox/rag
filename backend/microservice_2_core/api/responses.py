from schemas.pydantic_models import ErrorResponse

SESSION_RESPONSES = {401: {"model": ErrorResponse, "description": "Sesión ausente, inválida o vencida"}}
ADMIN_RESPONSES = {
    **SESSION_RESPONSES,
    403: {"model": ErrorResponse, "description": "La cuenta no es de administrador"},
}
TENANT_RESPONSES = {
    **SESSION_RESPONSES,
    404: {"model": ErrorResponse, "description": "El recurso no existe o es de otro tenant"},
}
