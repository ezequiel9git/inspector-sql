class Configuracion:
    """Configuración general de Inspector SQL."""

    MAX_CONTENT_LENGTH = 1536 * 1024

    DIALECTO_PREDETERMINADO = "oracle"

    LONGITUD_MAXIMA_CONSULTA = 50_000

    DIALECTOS_ADMITIDOS = (
        "oracle",
        "postgres",
        "mysql",
        "tsql",
        "sqlite",
    )

    VERSION = "0.10.0"
