import hashlib
import psycopg2
from schemas.payloads import validate_payload, PayloadError
import json
import hmac
from unittest.mock import patch, MagicMock
import pika
import requests
from controllers import message_controller as mc
from controllers.message_controller import (
    process_product_message, send_feedback_to_odoo, build_embedding_text, is_safe_webhook_url,
)


def _preparar_db(mock_get_db, fetchone_values):
    mock_conn, mock_cursor = MagicMock(), MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    mock_get_db.return_value = mock_conn
    if isinstance(fetchone_values, list):
        mock_cursor.fetchone.side_effect = fetchone_values
    else:
        mock_cursor.fetchone.return_value = fetchone_values
    return mock_conn, mock_cursor


def _cola_publicada(channel):
    return channel.basic_publish.call_args.kwargs["routing_key"]


PRODUCTO = {
    "api_key": "valid_key", "action": "sync", "variant_id": 123,
    "display_name": "[SKU1] Product Name", "company_id": 1, "company_name": "Test Co",
}


# ------------------------- Autenticación -------------------------
@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.send_feedback_to_odoo')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_api_key_invalida_va_a_parking_y_notifica(mock_vector, mock_feedback, mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    _, mock_cursor = _preparar_db(mock_get_db, None)

    process_product_message(channel, method, None, json.dumps({"api_key": "x", "action": "sync", "variant_id": 1}))

    mock_cursor.execute.assert_called_once()
    mock_vector.assert_not_called()
    assert _cola_publicada(channel) == mc.Config.PARKING_QUEUE_NAME
    channel.basic_ack.assert_called_once()
    channel.basic_nack.assert_not_called()
    mock_feedback.assert_called_once()


# ------------------------- Eliminación -------------------------
@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_eliminar_producto(mock_vector, mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    mock_conn, mock_cursor = _preparar_db(mock_get_db, (99,))

    process_product_message(channel, method, None,
                            json.dumps({"api_key": "valid_key", "action": "delete", "variant_id": 123}))

    assert mock_cursor.execute.call_count == 2
    sql, params = mock_cursor.execute.call_args_list[1][0]
    assert "DELETE FROM product_embeddings" in sql
    assert params == (123, 99)
    mock_vector.assert_not_called()
    mock_conn.commit.assert_called_once()
    channel.basic_ack.assert_called_once()


# ------------------------- Sincronización de productos -------------------------
@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_producto_nuevo_se_vectoriza_y_guarda_hash(mock_vector, mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    # 1) auth -> tenant 99   2) compañía existe   3) no hay fila previa   4) sin keywords reutilizables
    mock_conn, mock_cursor = _preparar_db(mock_get_db, [(99,), (1,), None, None])
    mock_vector.return_value = [0.5, 0.5]

    process_product_message(channel, method, None, json.dumps(PRODUCTO))

    assert mock_cursor.execute.call_count == 5
    sql, params = mock_cursor.execute.call_args_list[4][0]
    assert "INSERT INTO product_embeddings" in sql
    assert params[0] == 123
    assert params[1] == 99
    assert params[3] == "Product Name"
    assert params[19] == [0.5, 0.5]
    assert len(params[20]) == 64  # sha256 hex
    assert params[23] is None              # keywords pendientes (las genera el hilo de enriquecimiento)
    assert len(params[24]) == 64           # keywords_source_hash
    assert params[25] == "product name"    # search_text normalizado
    mock_conn.commit.assert_called_once()
    channel.basic_ack.assert_called_once()


@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_texto_sin_cambios_no_revectoriza(mock_vector, mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    texto = build_embedding_text(PRODUCTO, "Product Name")
    hash_actual = mc.compute_content_hash(texto)
    _, mock_cursor = _preparar_db(mock_get_db, [(99,), (1,), (hash_actual, None, None), None])

    process_product_message(channel, method, None, json.dumps(PRODUCTO))

    mock_vector.assert_not_called()
    sql = mock_cursor.execute.call_args_list[-1][0][0]
    assert "UPDATE product_embeddings" in sql
    channel.basic_ack.assert_called_once()


@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.send_feedback_to_odoo')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_compania_desactivada_va_a_parking(mock_vector, mock_feedback, mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    mock_conn, _ = _preparar_db(mock_get_db, [(99,), (False,)])

    process_product_message(channel, method, None, json.dumps(PRODUCTO))

    mock_vector.assert_not_called()
    mock_conn.rollback.assert_called_once()
    mock_conn.commit.assert_not_called()
    assert _cola_publicada(channel) == mc.Config.PARKING_QUEUE_NAME
    mock_feedback.assert_called_once()


# ------------------------- Handshake -------------------------
@patch('controllers.message_controller.get_db_connection')
def test_handshake_registra_companias(mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    mock_conn, mock_cursor = _preparar_db(mock_get_db, (99,))
    payload = json.dumps({"api_key": "valid_key", "action": "sync_companies",
                          "companies": [{"id": 10, "name": "Empresa A"}, {"id": 20, "name": "Empresa B"}]})

    process_product_message(channel, method, None, payload)

    assert mock_cursor.execute.call_count == 3
    sql, params = mock_cursor.execute.call_args_list[2][0]
    assert "INSERT INTO user_companies" in sql
    assert params == (99, "20", "Empresa B")
    mock_conn.commit.assert_called_once()
    channel.basic_ack.assert_called_once()


# ------------------------- Mensajes inválidos -------------------------
@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.send_feedback_to_odoo')
def test_json_invalido_va_a_parking_sin_bucle(mock_feedback, mock_get_db, mock_rabbitmq_channel):
    """Regresión: antes un JSON inválido se reencolaba infinitamente (requeue=True)."""
    channel, method = mock_rabbitmq_channel

    process_product_message(channel, method, None, "esto_no_es_un_json_valido")

    mock_get_db.assert_not_called()
    channel.basic_nack.assert_not_called()
    assert _cola_publicada(channel) == mc.Config.PARKING_QUEUE_NAME
    channel.basic_ack.assert_called_once()
    mock_feedback.assert_called_once()


@patch('controllers.message_controller.get_db_connection')
def test_accion_desconocida_va_a_parking(mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    mock_conn, _ = _preparar_db(mock_get_db, (99,))

    process_product_message(channel, method, None,
                            json.dumps({"api_key": "valid_key", "action": "accion_inventada", "variant_id": 1}))

    mock_conn.commit.assert_not_called()
    assert _cola_publicada(channel) == mc.Config.PARKING_QUEUE_NAME
    channel.basic_ack.assert_called_once()
    mock_conn.close.assert_not_called()


# ------------------------- Errores transitorios y reintentos -------------------------
@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.send_feedback_to_odoo')
def test_error_de_bd_se_envia_a_reintento(mock_feedback, mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    mock_conn, mock_cursor = _preparar_db(mock_get_db, (99,))
    mock_cursor.execute.side_effect = Exception("Fatal DB Error")

    process_product_message(channel, method, None,
                            json.dumps({"api_key": "valid_key", "action": "delete", "variant_id": 123}))

    mock_conn.rollback.assert_called_once()
    assert _cola_publicada(channel) == mc.Config.RETRY_QUEUE_NAME
    headers = channel.basic_publish.call_args.kwargs["properties"].headers
    assert headers["x-retry-count"] == 1
    channel.basic_ack.assert_called_once()
    channel.basic_nack.assert_not_called()
    mock_feedback.assert_not_called()  # no se molesta a Odoo en cada reintento
    mock_conn.close.assert_not_called()


@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.send_feedback_to_odoo')
def test_error_tras_maximo_de_reintentos_va_a_parking(mock_feedback, mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    _, mock_cursor = _preparar_db(mock_get_db, (99,))
    mock_cursor.execute.side_effect = Exception("Fatal DB Error")
    props = pika.BasicProperties(headers={"x-retry-count": mc.Config.MAX_RETRIES})

    process_product_message(channel, method, props,
                            json.dumps({"api_key": "valid_key", "action": "delete", "variant_id": 123}))

    assert _cola_publicada(channel) == mc.Config.PARKING_QUEUE_NAME
    mock_feedback.assert_called_once()
    channel.basic_ack.assert_called_once()


# ------------------------- Texto a vectorizar -------------------------
def test_texto_v1_identico_al_formato_original():
    """Regresión: v1 debe producir exactamente el mismo texto que la versión anterior."""
    data = {"company_name": "Gudyz", "category": "Juguetes", "price_included": 11.5, "currency": "USD",
            "tax_percent": 15, "price_excluded": 10, "description": "Juguete resistente",
            "accessories": "Pelota", "alternatives": "Cuerda"}
    esperado = (
        "Company: Gudyz. Product: Mordedor. Category: Juguetes. "
        "Price: 11.5 USD (Final price including 15% tax). "
        "Base price without tax is 10 USD. "
        "Description: Juguete resistente. "
        "Accessories for this product: Pelota. "
        "Alternative products: Cuerda."
    )
    with patch.object(mc.Config, "EMBED_TEXT_VERSION", "v1"):
        assert build_embedding_text(data, "Mordedor") == esperado


def test_texto_v2_sin_precio_compania_ni_html():
    data = {"company_name": "Gudyz", "category": "Juguetes", "price_included": 11.5,
            "description": "<p>Juguete <b>resistente</b></p>"}
    with patch.object(mc.Config, "EMBED_TEXT_VERSION", "v2"):
        texto = build_embedding_text(data, "Mordedor")
    assert "Price" not in texto and "Company" not in texto
    assert "<" not in texto
    assert "Juguete resistente" in texto


# ------------------------- Seguridad del webhook (SSRF) -------------------------
def test_webhook_con_esquema_invalido_rechazado():
    assert is_safe_webhook_url("file:///etc/passwd") is False
    assert is_safe_webhook_url("") is False


@patch('controllers.message_controller.socket.getaddrinfo')
def test_webhook_a_ip_privada_rechazado(mock_dns):
    mock_dns.return_value = [(None, None, None, None, ("10.0.0.5", 80))]
    with patch.object(mc.Config, "ALLOW_PRIVATE_WEBHOOKS", False):
        assert is_safe_webhook_url("http://interno.local/webhook") is False


@patch('controllers.message_controller.socket.getaddrinfo')
def test_webhook_a_ip_publica_permitido(mock_dns):
    mock_dns.return_value = [(None, None, None, None, ("93.184.216.34", 443))]
    with patch.object(mc.Config, "ALLOW_PRIVATE_WEBHOOKS", False):
        assert is_safe_webhook_url("https://tienda.example.com/rag/webhook") is True


def test_webhook_privado_permitido_en_local():
    with patch.object(mc.Config, "ALLOW_PRIVATE_WEBHOOKS", True):
        assert is_safe_webhook_url("http://odoo:8069/rag/webhook") is True


# ------------------------- Feedback a Odoo -------------------------
@patch('controllers.message_controller.is_safe_webhook_url', return_value=True)
@patch('controllers.message_controller.requests.post')
def test_feedback_exitoso(mock_post, _mock_safe):
    mock_post.return_value.status_code = 200
    send_feedback_to_odoo("https://odoo.test/webhook", 123, "Error simulado")
    mock_post.assert_called_once()


@patch('controllers.message_controller.is_safe_webhook_url', return_value=True)
@patch('controllers.message_controller.requests.post')
def test_feedback_con_odoo_caido_no_rompe(mock_post, _mock_safe):
    mock_post.side_effect = requests.exceptions.Timeout("Timeout error")
    send_feedback_to_odoo("https://odoo.test/webhook", 123, "Error simulado")
    mock_post.assert_called_once()


@patch('controllers.message_controller.requests.post')
def test_feedback_sin_url_no_hace_nada(mock_post):
    send_feedback_to_odoo(None, 123, "Error simulado")
    mock_post.assert_not_called()


@patch('controllers.message_controller.is_safe_webhook_url', return_value=False)
@patch('controllers.message_controller.requests.post')
def test_feedback_a_url_insegura_no_se_envia(mock_post, _mock_safe):
    send_feedback_to_odoo("http://169.254.169.254/latest", 123, "x")
    mock_post.assert_not_called()

@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_producto_sin_compania_se_guarda_como_global(mock_vector, mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    _, mock_cursor = _preparar_db(mock_get_db, [(99,), None, None])
    mock_vector.return_value = [0.1]
    payload = {**PRODUCTO, "company_id": "global", "company_name": "All Companies"}

    process_product_message(channel, method, None, json.dumps(payload))

    assert mock_cursor.execute.call_count == 4
    params = mock_cursor.execute.call_args_list[3][0][1]
    assert params[15] == "global"
    channel.basic_ack.assert_called_once()


def test_company_id_legacy_false_se_normaliza_a_global():
    """Compatibilidad: versiones viejas del módulo enviaban False."""
    assert mc.normalize_company_id(False) == "global"
    assert mc.normalize_company_id("False") == "global"
    assert mc.normalize_company_id(None) == "global"
    assert mc.normalize_company_id(3) == "3"


@patch('controllers.message_controller.is_safe_webhook_url', return_value=True)
@patch('controllers.message_controller.requests.post')
def test_feedback_va_firmado_con_hmac(mock_post, _mock_safe):
    send_feedback_to_odoo("https://odoo.test/api/rag/feedback", 7, "fallo", api_key="rag_abc")
    kwargs = mock_post.call_args.kwargs
    esperado = hmac.new(b"rag_abc", kwargs["data"], hashlib.sha256).hexdigest()
    assert kwargs["headers"]["X-RAG-Signature"] == esperado

# ------------------------- Hash incluye modelo y versión (arreglo 2) -------------------------
def test_hash_cambia_si_cambia_el_modelo_o_la_version():
    texto = "Product: Mordedor."
    with patch.object(mc.Config, "EMBEDDING_MODEL", "all-MiniLM-L6-v2"), \
         patch.object(mc.Config, "EMBED_TEXT_VERSION", "v1"):
        base = mc.compute_content_hash(texto)
    with patch.object(mc.Config, "EMBEDDING_MODEL", "multilingual-e5-small"), \
         patch.object(mc.Config, "EMBED_TEXT_VERSION", "v1"):
        otro_modelo = mc.compute_content_hash(texto)
    with patch.object(mc.Config, "EMBEDDING_MODEL", "all-MiniLM-L6-v2"), \
         patch.object(mc.Config, "EMBED_TEXT_VERSION", "v2"):
        otra_version = mc.compute_content_hash(texto)
    assert len(base) == 64
    assert base != otro_modelo
    assert base != otra_version


@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_cambio_de_modelo_obliga_a_revectorizar(mock_vector, mock_get_db, mock_rabbitmq_channel):
    """Regresión: antes, al cambiar el modelo se reutilizaba el vector del modelo anterior."""
    channel, method = mock_rabbitmq_channel
    texto = build_embedding_text(PRODUCTO, "Product Name")
    with patch.object(mc.Config, "EMBEDDING_MODEL", "modelo-viejo"):
        hash_viejo = mc.compute_content_hash(texto)
    _, mock_cursor = _preparar_db(mock_get_db, [(99,), (1,), (hash_viejo, None, None), None])
    mock_vector.return_value = [0.3]

    with patch.object(mc.Config, "EMBEDDING_MODEL", "modelo-nuevo"):
        process_product_message(channel, method, None, json.dumps(PRODUCTO))

    mock_vector.assert_called_once()
    sql, params = mock_cursor.execute.call_args_list[-1][0]
    assert "INSERT INTO product_embeddings" in sql
    assert params[22] == "modelo-nuevo"  # columna embedding_model
    channel.basic_ack.assert_called_once()


# ------------------------- Orden de eventos (arreglo 1) -------------------------
def test_normalize_event_ts():
    assert mc.normalize_event_ts(1700000000000000) == 1700000000000000
    assert mc.normalize_event_ts("456") == 456
    assert mc.normalize_event_ts(None) is None
    assert mc.normalize_event_ts(True) is None
    assert mc.normalize_event_ts("abc") is None
    assert mc.normalize_event_ts(0) is None
    assert mc.normalize_event_ts(-5) is None


@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_evento_viejo_se_descarta_sin_pisar_datos(mock_vector, mock_get_db, mock_rabbitmq_channel):
    """Regresión: un reintento atrasado ya no sobrescribe un precio/stock más nuevo."""
    channel, method = mock_rabbitmq_channel
    mock_conn, mock_cursor = _preparar_db(mock_get_db, [(99,), None])
    payload = {**PRODUCTO, "event_ts": 1000}

    process_product_message(channel, method, None, json.dumps(payload))

    assert mock_cursor.execute.call_count == 2
    assert "product_sync_versions" in mock_cursor.execute.call_args_list[1][0][0]
    mock_vector.assert_not_called()
    mock_conn.commit.assert_called_once()
    channel.basic_ack.assert_called_once()
    channel.basic_publish.assert_not_called()  # no va a retry ni parking


@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_evento_nuevo_registra_version_y_se_aplica(mock_vector, mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    ts = 1700000000000000
    # auth, versión aceptada, compañía registrada, sin hash previo
    mock_conn, mock_cursor = _preparar_db(mock_get_db, [(99,), (ts,), (1,), None, None])
    mock_vector.return_value = [0.5]
    payload = {**PRODUCTO, "event_ts": ts}

    process_product_message(channel, method, None, json.dumps(payload))

    assert mock_cursor.execute.call_count == 6
    sql_version, params_version = mock_cursor.execute.call_args_list[1][0]
    assert "product_sync_versions" in sql_version
    assert params_version == (99, 123, ts)
    assert "INSERT INTO product_embeddings" in mock_cursor.execute.call_args_list[5][0][0]
    mock_vector.assert_called_once()
    mock_conn.commit.assert_called_once()


@patch('controllers.message_controller.get_db_connection')
def test_delete_deja_lapida_de_version(mock_get_db, mock_rabbitmq_channel):
    """El borrado registra su versión: un create viejo que llegue después no resucita el producto."""
    channel, method = mock_rabbitmq_channel
    ts = 1700000000000000
    mock_conn, mock_cursor = _preparar_db(mock_get_db, [(99,), (ts,)])

    process_product_message(channel, method, None, json.dumps(
        {"api_key": "valid_key", "action": "delete", "variant_id": 123, "event_ts": ts}))

    assert mock_cursor.execute.call_count == 3
    assert "product_sync_versions" in mock_cursor.execute.call_args_list[1][0][0]
    sql, params = mock_cursor.execute.call_args_list[2][0]
    assert "DELETE FROM product_embeddings" in sql
    assert params == (123, 99)
    mock_conn.commit.assert_called_once()


@patch('controllers.message_controller.get_db_connection')
def test_delete_viejo_no_borra(mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    _, mock_cursor = _preparar_db(mock_get_db, [(99,), None])

    process_product_message(channel, method, None, json.dumps(
        {"api_key": "valid_key", "action": "delete", "variant_id": 123, "event_ts": 1000}))

    assert mock_cursor.execute.call_count == 2
    sqls = [c[0][0] for c in mock_cursor.execute.call_args_list]
    assert not any("DELETE FROM product_embeddings" in s for s in sqls)
    channel.basic_ack.assert_called_once()


# ------------------------- Reconciliación de huérfanos (arreglo 4) -------------------------
@patch('controllers.message_controller.get_db_connection')
def test_reconcile_borra_huerfanos_y_deja_lapidas(mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    ts = 1700000000000000
    mock_conn, mock_cursor = _preparar_db(mock_get_db, (99,))
    mock_cursor.fetchall.return_value = [(7,), (8,)]  # huérfanos encontrados

    process_product_message(channel, method, None, json.dumps(
        {"api_key": "valid_key", "action": "reconcile", "variant_ids": [2, 1, 2], "event_ts": ts}))

    assert mock_cursor.execute.call_count == 3
    sql_delete, params_delete = mock_cursor.execute.call_args_list[1][0]
    assert "DELETE FROM product_embeddings" in sql_delete
    margen = mc.Config.RECONCILE_GRACE_MINUTES * 60 * 1_000_000
    assert params_delete == (99, [1, 2], ts - margen)  # IDs únicos y ordenados
    sql_lapidas, params_lapidas = mock_cursor.execute.call_args_list[2][0]
    assert "product_sync_versions" in sql_lapidas
    assert params_lapidas == (99, [7, 8], ts)
    mock_conn.commit.assert_called_once()
    channel.basic_ack.assert_called_once()


@patch('controllers.message_controller.get_db_connection')
def test_reconcile_sin_huerfanos_no_crea_lapidas(mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    mock_conn, mock_cursor = _preparar_db(mock_get_db, (99,))
    mock_cursor.fetchall.return_value = []

    process_product_message(channel, method, None, json.dumps(
        {"api_key": "valid_key", "action": "reconcile", "variant_ids": [1], "event_ts": 1700000000000000}))

    assert mock_cursor.execute.call_count == 2
    mock_conn.commit.assert_called_once()


@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.send_feedback_to_odoo')
def test_reconcile_invalido_va_a_parking(mock_feedback, mock_get_db, mock_rabbitmq_channel):
    """Sin lista o sin event_ts no se borra nada: va a parking."""
    channel, method = mock_rabbitmq_channel
    mock_conn, _ = _preparar_db(mock_get_db, (99,))

    process_product_message(channel, method, None, json.dumps(
        {"api_key": "valid_key", "action": "reconcile", "variant_ids": "1,2", "event_ts": 1700000000000000}))

    mock_conn.commit.assert_not_called()
    assert _cola_publicada(channel) == mc.Config.PARKING_QUEUE_NAME
    mock_feedback.assert_called_once()


@patch('controllers.message_controller.get_db_connection')
def test_reconcile_sin_event_ts_va_a_parking(mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    mock_conn, _ = _preparar_db(mock_get_db, (99,))

    process_product_message(channel, method, None, json.dumps(
        {"api_key": "valid_key", "action": "reconcile", "variant_ids": [1]}))

    mock_conn.commit.assert_not_called()
    assert _cola_publicada(channel) == mc.Config.PARKING_QUEUE_NAME


# ------------------------- Clasificación de errores (punto 5) -------------------------
@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.send_feedback_to_odoo')
def test_dato_invalido_para_la_bd_va_directo_a_parking(mock_feedback, mock_get_db, mock_rabbitmq_channel):
    """Regresión: un DataError se reintentaba 3 veces aunque nunca se iba a arreglar."""
    channel, method = mock_rabbitmq_channel
    mock_conn, mock_cursor = _preparar_db(mock_get_db, (99,))
    mock_cursor.execute.side_effect = [None, psycopg2.DataError("value too long for type character varying(100)")]

    process_product_message(channel, method, None,
                            json.dumps({"api_key": "valid_key", "action": "delete", "variant_id": 123}))

    assert _cola_publicada(channel) == mc.Config.PARKING_QUEUE_NAME
    mock_conn.rollback.assert_called_once()
    mock_feedback.assert_called_once()
    channel.basic_ack.assert_called_once()


@patch('controllers.message_controller.reset_db_connection')
@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.send_feedback_to_odoo')
def test_bd_caida_reintenta_sin_gastar_reintentos(mock_feedback, mock_get_db, mock_reset, mock_rabbitmq_channel):
    """Regresión: con la base caída 1 minuto, los mensajes terminaban en parking."""
    channel, method = mock_rabbitmq_channel
    mock_get_db.side_effect = psycopg2.OperationalError("server closed the connection")
    props = pika.BasicProperties(headers={"x-retry-count": 2})

    process_product_message(channel, method, props, json.dumps(PRODUCTO))

    assert _cola_publicada(channel) == mc.Config.RETRY_QUEUE_NAME
    headers = channel.basic_publish.call_args.kwargs["properties"].headers
    assert headers["x-infra-retry-count"] == 1
    assert headers["x-retry-count"] == 2  # no se gasta el contador normal
    mock_reset.assert_called_once()
    mock_feedback.assert_not_called()
    channel.basic_ack.assert_called_once()


@patch('controllers.message_controller.reset_db_connection')
@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.send_feedback_to_odoo')
def test_bd_caida_demasiado_tiempo_va_a_parking(mock_feedback, mock_get_db, _mock_reset, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    mock_get_db.side_effect = psycopg2.OperationalError("down")
    props = pika.BasicProperties(headers={"x-infra-retry-count": mc.Config.INFRA_MAX_RETRIES})

    process_product_message(channel, method, props, json.dumps(PRODUCTO))

    assert _cola_publicada(channel) == mc.Config.PARKING_QUEUE_NAME
    mock_feedback.assert_called_once()


# ------------------------- Validación del payload (punto 7) -------------------------
@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.send_feedback_to_odoo')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_variant_id_invalido_va_a_parking_sin_reintentar(mock_vector, mock_feedback, mock_get_db, mock_rabbitmq_channel):
    """Regresión: variant_id='abc' causaba un error de BD que se reintentaba 3 veces."""
    channel, method = mock_rabbitmq_channel
    mock_conn, _ = _preparar_db(mock_get_db, (99,))

    process_product_message(channel, method, None, json.dumps({**PRODUCTO, "variant_id": "abc"}))

    mock_vector.assert_not_called()
    mock_conn.commit.assert_not_called()
    assert _cola_publicada(channel) == mc.Config.PARKING_QUEUE_NAME
    assert "variant_id" in mock_feedback.call_args[0][2]


def test_precio_fuera_de_rango_es_invalido():
    """NUMERIC(10,2) admite como máximo 99.999.999,99."""
    try:
        validate_payload({**PRODUCTO, "price_included": 150_000_000})
        assert False, "debió fallar"
    except PayloadError as e:
        assert "price_included" in str(e)


def test_categoria_demasiado_larga_es_invalida():
    try:
        validate_payload({**PRODUCTO, "category": "x" * 101})
        assert False, "debió fallar"
    except PayloadError as e:
        assert "category" in str(e)


def test_payloads_validos_de_odoo_pasan():
    validate_payload(PRODUCTO)
    validate_payload({"action": "delete", "variant_id": 5})
    validate_payload({"action": "sync_companies", "companies": [{"id": 1, "name": "A"}]})
    validate_payload({"action": "reconcile", "variant_ids": [1, 2], "event_ts": 1700000000000000})


# ------------------------- Compañía nueva sin consumir la secuencia -------------------------
@patch('controllers.message_controller.get_db_connection')
@patch('controllers.message_controller.embedding_service.generate_vector')
def test_compania_nueva_se_registra(mock_vector, mock_get_db, mock_rabbitmq_channel):
    channel, method = mock_rabbitmq_channel
    # auth, compañía no existe, sin fila previa, sin keywords reutilizables
    _, mock_cursor = _preparar_db(mock_get_db, [(99,), None, None, None])
    mock_vector.return_value = [0.1]

    process_product_message(channel, method, None, json.dumps(PRODUCTO))

    sqls = [c[0][0] for c in mock_cursor.execute.call_args_list]
    assert "SELECT is_active FROM user_companies" in sqls[1]
    assert "INSERT INTO user_companies" in sqls[2]
    # Regresión: los valores por defecto del panel de administración no llegaban a las compañías nuevas
    for column in ("default_llm_model", "default_welcome_message", "default_system_prompt"):
        assert column in sqls[2]
    channel.basic_ack.assert_called_once()


# ------------------------- Webhook: circuit breaker (punto 6) -------------------------
@patch('controllers.message_controller.is_safe_webhook_url', return_value=True)
@patch('controllers.message_controller.requests.post')
def test_circuit_breaker_deja_de_llamar_a_odoo_caido(mock_post, _mock_safe):
    """Regresión: con Odoo caído, cada mensaje esperaba el timeout completo del webhook."""
    mc._webhook_breaker.clear()
    mc._feedback_sent_at.clear()
    mock_post.side_effect = requests.exceptions.ConnectTimeout("caido")
    with patch.object(mc.Config, "WEBHOOK_BREAKER_THRESHOLD", 3):
        for variant in range(10):
            send_feedback_to_odoo("https://odoo-caido.test/api/rag/feedback", variant, "fallo")
    assert mock_post.call_count == 3


@patch('controllers.message_controller.is_safe_webhook_url', return_value=True)
@patch('controllers.message_controller.requests.post')
def test_circuit_breaker_se_reinicia_con_exito(mock_post, _mock_safe):
    mc._webhook_breaker.clear()
    mock_post.return_value.status_code = 200
    send_feedback_to_odoo("https://odoo-ok.test/api/rag/feedback", 1, "fallo")
    assert "https://odoo-ok.test/api/rag/feedback" not in mc._webhook_breaker

def test_texto_v3_limpia_markup_y_ficha_tecnica():
    data = {
        "category": "Oficina",
        "description": ("*• Iluminación RGB:* lámpara de 358 colores.\n\n"
                        "*ESPECIFICACIONES:*\nLongitud: 129.54cm.\nVataje máximo: 20 Vatios."),
    }
    with patch.object(mc.Config, "EMBED_TEXT_VERSION", "v3"):
        texto = build_embedding_text(data, "Lámpara de pie LED")
    assert texto == "Lámpara de pie LED. Oficina. Iluminación RGB: lámpara de 358 colores."
    assert "*" not in texto and "•" not in texto
    assert "Vataje" not in texto and "USD" not in texto


def test_texto_v3_corta_descripciones_largas():
    data = {"description": "palabra " * 200}
    with patch.object(mc.Config, "EMBED_TEXT_VERSION", "v3"), \
         patch.object(mc.Config, "EMBED_DESCRIPTION_CHARS", 100):
        texto = build_embedding_text(data, "Producto")
    assert len(texto) <= len("Producto. ") + 100 + 1