import sqlglot

consulta = """
SELECT nombre
FROM empleados
WHERE salario > 1500
"""

arbol = sqlglot.parse_one(
    consulta,
    read="oracle",
)

print("========== REPRESENTACIÓN SQL ==========")
print(arbol.sql(pretty=True, dialect="oracle"))

print("\n========== REPRESENTACIÓN INTERNA ==========")
print(repr(arbol))

print("\n========== TIPO DEL NODO RAÍZ ==========")
print(type(arbol).__name__)

print("\n========== ARGUMENTOS DEL NODO ==========")
print(arbol.args.keys())
