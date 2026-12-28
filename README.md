# crm_vagas

<!-- >>> CRM_VAGAS_FLUXO_START -->
## Fluxograma do Funil e Sincronismo LinkedIn

```mermaid
flowchart TD
    A["Agendador Windows (rodar_tudo_auto.bat)"] --> B["job_finder / job_recomendadas_finder"]
    A --> C["COMPANY_FINDER (retry curto)"]
    B --> D["AI_MATCHER (retry 503)"]
    C --> D
    D --> E["network_bot (guarda URL + cooldown)"]
    A --> F["network_sugestoes_bot (limite diario)"]
    E --> G[("SQLite: contatos<br/>origem | validado_em")]
    F --> G
    H["CSV Oficial LinkedIn<br/>(Carga inicial / Periodico)"] --> I["CRM_UI: importar_conexoes_csv()"]
    I -->|Match URL| J["Promove p/ ACEITO<br/>(preserva pos-aceite)"]
    I -->|Novo| K["Insere LINKEDIN_EXTERNO"]
    J --> G
    K --> G
    G --> L["followup_bot (so elegiveis / 1o grau)"]
    L --> M["job_apply_bot / Fila Manual"]
```
<!-- <<< CRM_VAGAS_FLUXO_END -->
