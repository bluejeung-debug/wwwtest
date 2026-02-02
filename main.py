# [확인용] 서강대 석사급 연구 + 휴게실(잡담) 하이브리드 버전
import streamlit as st
import os
import time
import google.generativeai as genai
from tavily import TavilyClient
from dotenv import load_dotenv

# 1. 환경 설정 로드
load_dotenv()

st.set_page_config(page_title="서강 역사 연구소", page_icon="🏛️", layout="wide")


# --- 안전장치: API 키 확인 ---
def get_api_key(key_name):
    key = os.getenv(key_name)
    if key: return key
    if key_name in st.secrets: return st.secrets[key_name]
    return None


google_api_key = get_api_key("GOOGLE_API_KEY")
tavily_api_key = get_api_key("TAVILY_API_KEY")

if not google_api_key or not tavily_api_key:
    st.error("🚨 API 키 설정이 필요합니다.")
    st.stop()

# --- 라이브러리 설정 ---
try:
    genai.configure(api_key=google_api_key)
    tavily = TavilyClient(api_key=tavily_api_key)
except Exception as e:
    st.error(f"설정 오류: {e}")
    st.stop()

# --- 사이드바: 모드 선택 ---
with st.sidebar:
    st.header("🏛️ 연구실 모드 설정")
    mode = st.radio(
        "기능을 선택하세요:",
        ["🎓 석사 학위 논문 연구", "☕ 대학원생 휴게실 (잡담)"],
        index=0
    )
    st.divider()
    st.caption("서강대 사학과 석사 과정 수준의\n엄밀한 사료 비판과 연구를 지향합니다.")

# --- 메인 타이틀 ---
if mode == "🎓 석사 학위 논문 연구":
    st.title("🎓 역사학 연구 에이전트 (Master's Level)")
    st.info("💡 1차 사료와 연구 성과(학설사)를 중심으로 엄밀하게 분석합니다.")
else:
    st.title("☕ 대학원생 휴게실")
    st.info("💡 연구 스트레스, 진로 고민, 잡담 등 무엇이든 편하게 이야기하세요.")


# --- 공통 함수: 모델 연결 (전수 조사 & 우회) ---
def get_gemini_response(prompt_text):
    candidates = [
        "gemini-1.5-flash", "gemini-1.5-pro", "gemini-1.0-pro", "gemini-pro",
        "models/gemini-1.5-flash", "models/gemini-1.5-pro"
    ]

    # 실제 API 목록 추가
    try:
        api_models = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
        candidates = list(set(api_models + candidates))
    except:
        pass

    last_error = None
    for model_name in candidates:
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(prompt_text)
            return response.text
        except Exception as e:
            last_error = e
            if "429" in str(e): time.sleep(5)
            continue

    return f"죄송합니다. 모델 연결에 실패했습니다. (오류: {str(last_error)})"


# --- 기능 1: 심층 연구 로직 ---
def run_research_mode(query):
    with st.status("📚 문헌 탐색 및 사료 비판 중...", expanded=True) as status:
        try:
            # 석사급을 위한 쿼리 세분화 (학설사, 원전 위주)
            search_queries = [
                f"{query} 학계 연구 동향 및 최신 쟁점",
                f"{query} 조선왕조실록 승정원일기 한국사데이터베이스 원문",
                f"{query} RISS DBpia 학술지 논문 분석",
                f"{query} primary sources historiography",
                f"{query} 통설과 수정주의 해석 비교"
            ]

            all_results = []
            seen_urls = set()

            for q in search_queries:
                status.write(f"🕵️ 문헌 고증 중: {q}...")
                try:
                    # 전문성 강화를 위해 블로그 등은 배제
                    search_result = tavily.search(
                        query=q, search_depth="advanced", max_results=3,
                        exclude_domains=["namu.wiki", "blog.naver.com", "tistory.com", "dcinside.com"]
                    )
                    for result in search_result.get('results', []):
                        if result['url'] not in seen_urls:
                            seen_urls.add(result['url'])
                            all_results.append(result)
                except:
                    continue

            # 핵심 자료 10개 선별
            final_results = all_results[:10]

            context_text = ""
            for idx, res in enumerate(final_results):
                content_preview = res['content'][:800]  # 읽는 양 증가
                context_text += f"[{idx + 1}] {content_preview}\n   (출처: {res['url']})\n\n"

            status.update(label="📝 학위 논문 수준으로 집필 중...", state="running")

            # 페르소나: 서강대 석사생 (엄밀함, 비판적)
            full_prompt = f"""
            당신은 역사학 전공 석사 과정 연구원입니다. (서강학파의 엄밀한 학풍을 지향합니다)
            사용자의 질문에 대해 수집된 문헌을 바탕으로 전문적인 학술 보고서를 작성하세요.

            [수집 문헌]
            {context_text}

            [질문]
            {query}

            [작성 원칙]
            1. **사료 비판**: 1차 사료(실록 등)와 2차 문헌(논문)을 명확히 구분하여 서술하십시오.
            2. **학설사 정리**: 해당 주제에 대한 기존 학계의 통설과 최근의 반론(쟁점)을 비교하십시오.
            3. **엄격한 인용**: 주관적 서술을 배제하고, 문장마다 근거가 되는 자료의 출처를 각주나 링크로 명시하십시오.
            4. **구성**: [서론: 문제 제기] - [본론: 사료 분석 및 쟁점] - [결론: 종합 및 제언]의 형식을 갖추십시오.
            5. **어조**: "합니다/했습니다"체가 아닌, 논문에 쓰이는 건조하고 전문적인 문체(평어체 혹은 정중한 보고서체)를 사용하십시오.
            """

            return get_gemini_response(full_prompt)

        except Exception as e:
            return f"연구 진행 중 오류 발생: {str(e)}"


# --- 기능 2: 휴게실 (잡담) 로직 ---
def run_chat_mode(query):
    # 검색 없이 순수 LLM 대화 (빠름)
    full_prompt = f"""
    당신은 역사학 연구실의 박식하고 유머러스한 선배 대학원생입니다.
    지금은 연구 시간이 아니라 휴게실에서 후배(사용자)와 커피를 마시며 담소를 나누는 시간입니다.

    [사용자 말]
    {query}

    [행동 지침]
    1. 검색을 하지 않고 당신의 배경지식과 공감 능력을 발휘하세요.
    2. 말투: 친근하고 위트 있게 (예: "아이고, 논문 쓰느라 고생이 많네.", "그건 사실 이런 맥락이지.")
    3. 주제: 연애, 진로, 역사 가십, 인생 상담 등 무엇이든 가능합니다.
    4. 역사적 지식을 은근히 섞어서 농담을 던지는 것을 좋아합니다.
    5. 너무 딱딱하게 굴지 마십시오. 여기는 휴게실입니다.
    """
    return get_gemini_response(full_prompt)


# --- 채팅 인터페이스 ---
if "messages" not in st.session_state:
    st.session_state["messages"] = [{"role": "assistant", "content": "어서 오게. 오늘은 연구를 진행할 텐가, 아니면 잠시 머리를 식힐 텐가?"}]

# 채팅 기록 표시
for msg in st.session_state.messages:
    st.chat_message(msg["role"]).write(msg["content"])

# 입력 처리
if prompt := st.chat_input("메시지를 입력하세요..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.chat_message("user").write(prompt)

    with st.chat_message("assistant"):
        message_placeholder = st.empty()

        # 모드에 따른 분기 처리
        if mode == "🎓 석사 학위 논문 연구":
            response_text = run_research_mode(prompt)
        else:
            # 잡담 모드는 로딩 바 없이 바로 응답
            with st.spinner("☕ 생각 정리 중..."):
                response_text = run_chat_mode(prompt)

        message_placeholder.write(response_text)
        st.session_state.messages.append({"role": "assistant", "content": response_text})