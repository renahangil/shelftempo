"""Interface translations. Dataset values and policy identifiers remain stable."""

import streamlit as st

LANGUAGES = ("English", "Português (Brasil)", "Español")
MESSAGES = {
    "1 · Choose history": ("1 · Escolha o histórico", "1 · Elige el historial"),
    "2 · Set shared inputs": (
        "2 · Defina as condições comuns",
        "2 · Define las condiciones comunes",
    ),
    "3 · Configure policies": (
        "3 · Configure as políticas",
        "3 · Configura las políticas",
    ),
    "4 · Interpret results": (
        "4 · Interprete os resultados",
        "4 · Interpreta los resultados",
    ),
    "Choose a product and period. Compare how two ordering rules affect service, average inventory and simulated cost.": (
        "Escolha um produto e um período. Compare como duas regras de reposição afetam o atendimento, o estoque médio e o custo simulado.",
        "Elige un producto y un período. Compara cómo dos reglas de reposición afectan el servicio, el inventario medio y el costo simulado.",
    ),
    "History → Shared inputs → Policies → Results": (
        "Histórico → Condições comuns → Políticas → Resultados",
        "Historial → Condiciones comunes → Políticas → Resultados",
    ),
    "No validated dataset release is active.": (
        "Nenhuma versão validada dos dados está ativa.",
        "No hay una versión validada de los datos activa.",
    ),
    "Dataset version: {version}": (
        "Versão dos dados: {version}",
        "Versión de los datos: {version}",
    ),
    "No products with daily sales data are available.": (
        "Nenhum produto tem vendas diárias disponíveis.",
        "No hay productos con ventas diarias disponibles.",
    ),
    "Choose a product": ("Escolha um produto", "Elige un producto"),
    "Sales date range": ("Período de vendas", "Período de ventas"),
    "Select up to {limit} days, including both dates. Use the arrow keys in the calendar and Enter to select each date.": (
        "Selecione até {limit} dias, incluindo início e fim. Use as setas no calendário e Enter para selecionar cada data.",
        "Selecciona hasta {limit} días, incluidas ambas fechas. Usa las flechas en el calendario y pulsa Enter para elegir cada fecha.",
    ),
    "Select both a start and an end date.": (
        "Selecione as datas inicial e final.",
        "Selecciona una fecha inicial y una final.",
    ),
    "Choose a range of 1 to {limit} days.": (
        "Escolha um período de 1 a {limit} dias.",
        "Elige un período de 1 a {limit} días.",
    ),
    "The active dataset changed while loading sales. Try again shortly.": (
        "A versão dos dados mudou durante a leitura das vendas. Tente novamente em breve.",
        "La versión de los datos cambió durante la carga de las ventas. Inténtalo de nuevo en breve.",
    ),
    "The selected product is unavailable in the new dataset. Choose another product.": (
        "O produto selecionado está indisponível na nova versão dos dados. Escolha outro produto.",
        "El producto seleccionado no está disponible en la nueva versión de los datos. Elige otro producto.",
    ),
    "The selected period is unavailable in the new dataset. Choose a new date range.": (
        "O período selecionado está indisponível na nova versão dos dados. Escolha outro período.",
        "El período seleccionado no está disponible en la nueva versión de los datos. Elige otro intervalo.",
    ),
    "Sales data is unavailable for {missing} of {total} days.": (
        "Faltam dados de vendas em {missing} de {total} dias.",
        "Faltan datos de ventas en {missing} de {total} días.",
    ),
    "Daily historical sales": (
        "Vendas históricas diárias",
        "Ventas históricas diarias",
    ),
    "Date": ("Data", "Fecha"),
    "Eligible sales (units)": (
        "Vendas elegíveis (unidades)",
        "Ventas elegibles (unidades)",
    ),
    "Unavailable": ("Indisponível", "Sin datos"),
    "Choose a fully covered date range to run a comparison.": (
        "Escolha um período sem datas ausentes para comparar. Zero indica um dia coberto sem vendas elegíveis.",
        "Elige un período sin fechas faltantes. Cero indica un día cubierto sin ventas elegibles.",
    ),
    "The sales database is unavailable. Try again shortly.": (
        "A base de vendas está indisponível. Tente novamente em breve.",
        "La base de ventas no está disponible. Inténtalo de nuevo en breve.",
    ),
    "The local sales database is unavailable. Check Docker and rerun the app.": (
        "A base local está indisponível. Verifique o Docker e execute novamente.",
        "La base local no está disponible. Comprueba Docker y vuelve a ejecutar la aplicación.",
    ),
    "This preview is running. Connect a sales source to compare policies.": (
        "Esta prévia está ativa. Conecte uma fonte de vendas para comparar políticas.",
        "Esta vista previa está activa. Conecta una fuente de ventas para comparar políticas.",
    ),
    "Simulation assumptions and data source": (
        "Premissas da simulação e fonte de dados",
        "Supuestos de la simulación y fuente de datos",
    ),
    "Both policies use eligible sales as a proxy for demand. The initial pipeline is empty. Deliveries arrive before sales and orders are placed after sales. Unmet units are lost. Inventory, lead time and costs are simulated.": (
        "Ambas as políticas usam vendas elegíveis como aproximação da demanda. Não há pedidos em trânsito no início. Entregas chegam antes das vendas e pedidos são feitos após as vendas. Unidades não atendidas são perdidas. Estoque, prazo e custos são simulados.",
        "Ambas políticas usan ventas elegibles como aproximación de la demanda. Al inicio no hay pedidos en tránsito. Las entregas llegan antes de las ventas y los pedidos se hacen después. Las unidades no atendidas se pierden. El inventario, el plazo y los costos son simulados.",
    ),
    "Source": ("Fonte", "Fuente"),
    "Initial stock (units)": (
        "Estoque inicial (unidades)",
        "Inventario inicial (unidades)",
    ),
    "Lead time (days)": ("Prazo de entrega (dias)", "Plazo de entrega (días)"),
    "Days between placing an order and receiving it.": (
        "Dias entre fazer um pedido e receber o lote.",
        "Días entre hacer un pedido y recibir el lote.",
    ),
    "Holding cost per unit-day": (
        "Custo de manter uma unidade por dia",
        "Costo de mantener una unidad por día",
    ),
    "Fixed cost per order": ("Custo fixo por pedido", "Costo fijo por pedido"),
    "Penalty per lost unit": (
        "Penalidade por unidade não atendida",
        "Penalización por unidad no atendida",
    ),
    "Costs are in illustrative currency units.": (
        "Os custos usam unidades monetárias ilustrativas.",
        "Los costos usan unidades monetarias ilustrativas.",
    ),
    "Periodic order-up-to": (
        "Revisão periódica com estoque-alvo",
        "Revisión periódica con inventario objetivo",
    ),
    "Reorder point with fixed lot": (
        "Ponto de reposição com lote fixo",
        "Punto de pedido con lote fijo",
    ),
    "First review date": ("Data da primeira revisão", "Fecha de la primera revisión"),
    "Review interval (days)": (
        "Intervalo de revisão (dias)",
        "Intervalo de revisión (días)",
    ),
    "Order-up-to target (units)": (
        "Estoque-alvo (unidades)",
        "Inventario objetivo (unidades)",
    ),
    "Reorder point (units)": (
        "Ponto de reposição (unidades)",
        "Punto de pedido (unidades)",
    ),
    "Order lot size (units)": (
        "Lote de reposição (unidades)",
        "Tamaño del lote (unidades)",
    ),
    "Review every {days} days and replenish up to {units} units.": (
        "Revise a cada {days} dias e reponha até {units} unidades.",
        "Revisa cada {days} días y repón hasta {units} unidades.",
    ),
    "Order {lot} units when the inventory position reaches {point} units or less.": (
        "Peça {lot} unidades quando a posição de estoque atingir {point} unidades ou menos.",
        "Pide {lot} unidades cuando la posición de inventario llegue a {point} unidades o menos.",
    ),
    "Run comparison": ("Comparar políticas", "Comparar políticas"),
    "Check the scenario inputs.": (
        "Revise os parâmetros do cenário.",
        "Revisa los parámetros del escenario.",
    ),
    "The lead time exceeds the supported calendar range.": (
        "O prazo de entrega ultrapassa o calendário suportado.",
        "El plazo de entrega supera el calendario admitido.",
    ),
    "Settings changed. Run comparison again to update results.": (
        "Os parâmetros mudaram. Compare novamente para atualizar o resultado.",
        "Los parámetros cambiaron. Repite la comparación para actualizar el resultado.",
    ),
    "Total demand is zero. Unit fill rate is unavailable for both policies.": (
        "A demanda total é zero. A taxa de atendimento não se aplica às duas políticas.",
        "La demanda total es cero. La tasa de servicio no se aplica a ninguna política.",
    ),
    "Policy": ("Política", "Política"),
    "Unit fill rate": (
        "Taxa de atendimento em unidades",
        "Tasa de servicio en unidades",
    ),
    "Lost units": ("Unidades não atendidas", "Unidades no atendidas"),
    "Days with unmet demand": (
        "Dias com demanda não atendida",
        "Días con demanda no atendida",
    ),
    "Mean closing stock (units)": (
        "Estoque médio ao fim do dia (unidades)",
        "Inventario medio al cierre (unidades)",
    ),
    "Orders placed": ("Pedidos feitos", "Pedidos realizados"),
    "Closing pipeline (units)": (
        "Pedidos em trânsito ao final (unidades)",
        "Pedidos en tránsito al cierre (unidades)",
    ),
    "Modeled cost (currency units)": (
        "Custo simulado (unidades monetárias)",
        "Costo simulado (unidades monetarias)",
    ),
    "Daily simulated closing inventory": (
        "Estoque diário simulado ao fim do dia",
        "Inventario diario simulado al cierre",
    ),
    "Chart and table": ("Gráfico e tabela", "Gráfico y tabla"),
    "Table only": ("Somente tabela", "Solo tabla"),
    "Results view": ("Visualização dos resultados", "Vista de resultados"),
    "The table lists the same daily closing inventory values as the chart.": (
        "A tabela contém os mesmos estoques diários do gráfico.",
        "La tabla contiene los mismos inventarios diarios que el gráfico.",
    ),
    "Closing inventory (units)": (
        "Estoque final (unidades)",
        "Inventario al cierre (unidades)",
    ),
    "units": ("unidades", "unidades"),
    "Daily closing inventory for both policies. The same values follow in the table.": (
        "Estoque diário das duas políticas. Os mesmos valores aparecem na tabela.",
        "Inventario diario de ambas políticas. Los mismos valores aparecen en la tabla.",
    ),
    "Compared with the fixed-lot policy, periodic review changes average stock by {stock} units and simulated cost by {cost} currency units. Zero means a tie.": (
        "Em relação ao lote fixo, a revisão periódica altera o estoque médio em {stock} unidades e o custo simulado em {cost} unidades monetárias. Zero indica empate.",
        "Frente al lote fijo, la revisión periódica cambia el inventario medio en {stock} unidades y el costo simulado en {cost} unidades monetarias. Cero indica empate.",
    ),
    "Service difference (periodic minus fixed lot): {delta} percentage points.": (
        "Diferença de atendimento (revisão periódica menos lote fixo): {delta} pontos percentuais.",
        "Diferencia de servicio (revisión periódica menos lote fijo): {delta} puntos porcentuales.",
    ),
    "SKU {sku} · {start} to {end} · Dataset version: {version}": (
        "SKU {sku} · {start} a {end} · Versão dos dados: {version}",
        "SKU {sku} · {start} a {end} · Versión de los datos: {version}",
    ),
}


def tr(message, **values):
    language = st.session_state.get("language", "English")
    template = (
        message
        if language == "English"
        else MESSAGES[message][LANGUAGES.index(language) - 1]
    )
    return template.format(**values)


def number(value, spec):
    text = format(value, spec)
    return (
        text
        if st.session_state.get("language") == "English"
        else text.replace(".", ",")
    )


def day_label(day):
    return (
        day.isoformat()
        if st.session_state.get("language") == "English"
        else day.strftime("%d/%m/%Y")
    )
