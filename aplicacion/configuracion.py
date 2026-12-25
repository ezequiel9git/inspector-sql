class Configuracion:
    """Configuración general de Inspector SQL."""

    MAX_CONTENT_LENGTH = 1536 * 1024

    # El servidor está pensado para uso local, no para exposición pública.
    TRUSTED_HOSTS = ["127.0.0.1", "localhost"]

    DIALECTO_PREDETERMINADO = "oracle"

    LONGITUD_MAXIMA_CONSULTA = 50_000

    DIALECTOS_ADMITIDOS = (
        "oracle",
        "postgres",
        "mysql",
        "tsql",
        "sqlite",
    )

    VERSION = "0.13.0"
