import streamlit as st
import boto3
import json
import uuid
import os
import psycopg2
from psycopg2.extras import RealDictCursor

# --- CONFIGURACIÓN DE LA PÁGINA ---
st.set_page_config(
    page_title="Event Assistant v9",
    page_icon="👨‍🍳",
    layout="wide"
)

# --- CONFIGURACIÓN DE AWS & DB ---
AGENT_ARN = os.getenv("AGENT_RUNTIME_ARN")
REGION = os.getenv("AWS_REGION", "eu-central-1")
# Se recomienda pasar el nombre del secreto por env var desde CDK
DB_SECRET_NAME = os.getenv("DB_SECRET_NAME", "DB_DATA") 

# Clientes AWS
agent_core_client = boto3.client('bedrock-agentcore', region_name=REGION)
secrets_client = boto3.client('secretsmanager', region_name=REGION)

if "session_id" not in st.session_state:
    st.session_state.session_id = f"session-{uuid.uuid4().hex}"

# --- LÓGICA DE BASE DE DATOS ---

@st.cache_resource
def get_db_connection_params():
    """Obtiene credenciales de Secrets Manager"""
    try:
        response = secrets_client.get_secret_value(SecretId=DB_SECRET_NAME)
        return json.loads(response['SecretString'])
    except Exception as e:
        st.error(f"Error obteniendo secretos: {e}")
        return None

@st.cache_data(ttl=600) # Caché de 10 min para no saturar la DB
def get_product_thumbnail(product_id):
    """Consulta la URL de la imagen en la base de datos"""
    creds = get_db_connection_params()
    if not creds: return None
    
    conn = None
    try:
        conn = psycopg2.connect(
            host=creds['host'],
            database=creds.get('dbname', 'EventAssistantDB'),
            user=creds['username'],
            password=creds['password'],
            port=creds.get('port', 5432),
            sslmode='require'
        )
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Buscamos por el ID que nos dio el Agente
            cur.execute("SELECT thumbnail FROM products WHERE id = %s;", (product_id,))
            result = cur.fetchone()
            return result['thumbnail'] if result else None
    except Exception as e:
        print(f"Error DB thumbnail: {e}")
        return None
    finally:
        if conn: conn.close()

# --- FUNCIÓN DE COMUNICACIÓN CON EL AGENTE ---
def call_event_assistant_agent(prompt):
    try:
        payload_dict = {"input": {"prompt": prompt}}
        binary_payload = json.dumps(payload_dict).encode('utf-8')

        response = agent_core_client.invoke_agent_runtime(
            agentRuntimeArn=AGENT_ARN,
            runtimeSessionId=st.session_state.session_id,
            payload=binary_payload,
            qualifier="DEFAULT",
            contentType="application/json",
            accept="application/json"
        )

        # 1. Read and decode the response
        response_body = response['payload'].read().decode('utf-8')
        parsed_body = json.loads(response_body)

        # 2. Safely extract the text. 
        # Check for different possible structures (some agents return 'output' or 'message')
        if 'message' in parsed_body and 'content' in parsed_body['message']:
            raw_text = parsed_body['message']['content'][0]['text']
        elif 'output' in parsed_body:
            raw_text = parsed_body['output']
        else:
            # Fallback for debugging
            st.error(f"Unexpected response format: {parsed_body.keys()}")
            return None

        # 3. Clean Markdown JSON blocks
        if "```json" in raw_text:
            raw_text = raw_text.split("```json")[1].split("```")[0]
        elif "```" in raw_text:
            raw_text = raw_text.split("```")[1].split("```")[0]

        return json.loads(raw_text.strip())

    except KeyError as e:
        st.error(f"Error de estructura (KeyError): No se encontró la clave {e}")
        return None
    except json.JSONDecodeError as e:
        st.error(f"El Agente no devolvió un JSON válido: {str(e)}")
        return None
    except Exception as e:
        st.error(f"Error en Bedrock: {str(e)}")
        return None

# --- ESTILOS ---
st.markdown("""
    <style>
    .price-tag { color: #2e7d32; font-weight: bold; font-size: 1.2em; }
    .stMetric { background-color: #f8f9fa; padding: 10px; border-radius: 10px; border: 1px solid #eee; }
    </style>
    """, unsafe_allow_html=True)

# --- INTERFAZ ---
st.title("👨‍🍳 Event Assistant")
st.subheader("Diseño de experiencias gastronómicas premium")

query = st.text_input("¿Qué evento deseas organizar?", placeholder="Ej: Cena de gala para 10...")

if query:
    with st.spinner("🧠 El arquitecto está analizando el inventario..."):
        data = call_event_assistant_agent(query)
        
        if data and isinstance(data, dict):
            analysis = data.get('event_analysis', {})
            st.divider()
            st.markdown(f"## 🌟 {analysis.get('vibe_strategy', 'Propuesta')}")
            
            if analysis.get('upsell_justification'):
                st.info(analysis.get('upsell_justification'))
            
            m1, m2, m3 = st.columns(3)
            m1.metric("Presupuesto", f"{analysis.get('estimated_total_budget', 0):.2f} €")
            m2.metric("Invitados", analysis.get('guest_count', 0))
            m3.metric("Estatus", "Validado")

            st.divider()
            st.subheader("🛒 Selección de Productos")
            
            for item in data.get('shopping_list_by_need', []):
                st.markdown(f"#### 📍 {item.get('need')}")
                
                options = item.get('options', [])
                if options:
                    grid_cols = st.columns(3)
                    for idx, option in enumerate(options):
                        prod = option.get('product_info', {})
                        product_id = prod.get('id')
                        
                        # --- NUEVA LÓGICA DE IMAGEN DINÁMICA ---
                        thumbnail_url = get_product_thumbnail(product_id)
                        # Fallback si no hay imagen en DB
                        if not thumbnail_url:
                            thumbnail_url = "[https://images.unsplash.com/photo-1555244162-803834f70033?q=80&w=400](https://images.unsplash.com/photo-1555244162-803834f70033?q=80&w=400)"

                        with grid_cols[idx % 3]:
                            with st.container(border=True):
                                st.image(thumbnail_url, use_container_width=True)
                                
                                st.markdown(f"**{prod.get('display_name')}**")
                                st.markdown(f"<span class='price-tag'>{prod.get('unit_price', 0)} €</span>", unsafe_allow_html=True)
                                st.write(f"_{option.get('reasoning')}_")
                                
                                with st.expander("Ficha Técnica"):
                                    st.caption(f"ID: {product_id}")
                                    st.write(f"**Legal:** {prod.get('legal_name')}")
                                    st.write(f"**Tier:** {option.get('tier')}")
            
            st.divider()
            with st.expander("💡 Consejos del Event Assistant", expanded=True):
                for tip in data.get('checklist_pro_tips', []):
                    st.write(f"✅ {tip}")
else:
    st.info("Introduce los detalles de tu evento para comenzar.")
