# [확인용] LangChain 없는 순정 버전 (클라우드/로컬 하이브리드 배포형)
import streamlit as st
import os
import time
import google.generativeai as genai
from tavily import TavilyClient
from dotenv import load_dotenv

# 1. 환경 설정 로드 (로컬 환경용)
load_dotenv()

st.set_page_config(page_title="역사 연구 에이전트", page_icon="📜", layout="wide")


# --- 안전장치: API 키 확인 (로컬 + 클라우드 호환) ---
def get_api_key(key_name):
    # 1. 로컬 .env 파일에서 찾기
    key = os.getenv(key_name)
    if key:
        return key
    # 2. 스트림릿 클라우드 Secrets에서 찾기
    if key_name in st.secrets:
        return st.secrets[key_name]
    return None


google_api_key = get_api_key("GOOGLE_API_KEY")
tavily_api_key = get_api_key("TAVILY_API_KEY")

if not google_api_key or not tavily_api_key:
    st.error("🚨 API 키가 설정되지 않았습니다.")
    st.info("로컬 환경이면 .env 파일을, 클라우드 환경이면 Secrets 설정을 확인해주세요.")
    st.stop()

# --- 순정 라이브러리 설정 (LangChain 미사용) ---
# 구글 Gemini 설정
try:
    genai.configure(api_key=google_api_key)
    # Tavily 검색 설정
    tavily = TavilyClient(api_key=tavily_api_key)
except Exception as e:
    st.error(f"라이브러리 설정 오류: {e}")
    st.stop()

st.title("📜 역사 연구 AI : 나만의 지도 교수")
st.caption("심층 논문 탐색 | 사료 교차 검증 | 학설 및 쟁점 분석")
st.info("💡 모바일/PC 어디서든 접속 가능하며, 429/404 오류 발생 시 자동으로 우회합니다.")


# 2. 핵심 연구 로직 (Deep Research -> 분석 -> 답변)
def run_research(query):
    # (1) 검색 단계
    with st.status("📚 교수님의 서재에서 문헌을 샅샅이 뒤지는 중...", expanded=True) as status:
        try:
            # [수정] Deep Search를 위한 다각도 쿼리 확장
            search_queries = [
                f"{query} 역사적 배경과 전개 과정 심층 분석",
                f"{query} 주요 쟁점 및 학설 대립 연구",
                f"{query} RISS DBpia KISS 학술 논문 검색",  # 학술 DB 타겟팅
                f"{query} 조선왕조실록 승정원일기 비변사등록 원문",  # 1차 사료 확대
                f"{query} 역사학보 한국사연구 진단학보 논문",  # 주요 학술지 타겟팅
            ]

            all_results = []
            seen_urls = set()  # 중복 URL 제거용

            # 다중 쿼리로 반복 검색 수행
            for i, q in enumerate(search_queries):
                status.write(f"🕵️ [{i + 1}/5] 문헌 탐색 중: {q}...")
                try:
                    search_result = tavily.search(
                        query=q,
                        search_depth="advanced",
                        max_results=3,  # [수정] 쿼리당 결과 수를 5->3으로 줄여 토큰 절약
                        # 비전문적 도메인 차단
                        exclude_domains=["blog.naver.com", "tistory.com", "brunch.co.kr", "velog.io", "namu.wiki",
                                         "dcinside.com", "fmkorea.com"]
                    )

                    for result in search_result.get('results', []):
                        url = result['url']
                        if url not in seen_urls:
                            # 2차 필터링: URL에 블로그 키워드가 있으면 스킵
                            if not any(domain in url for domain in ["blog.naver", "tistory", "brunch", "cafe.naver"]):
                                seen_urls.add(url)
                                all_results.append(result)
                except Exception as e:
                    continue  # 특정 쿼리 실패해도 계속 진행

            # [수정] 검색 결과 최적화 (토큰 한도 초과 방지)
            # 너무 많은 자료는 429 오류의 주범이므로 상위 7~10개 핵심 자료만 선별
            final_results = all_results[:8]

            if not final_results:
                status.write("⚠️ 전문 자료 확보가 어려워 일반 검색으로 범위를 넓힙니다.")
                fallback = tavily.search(query=query, search_depth="advanced", max_results=5)
                final_results = fallback.get('results', [])
            else:
                status.write(f"✅ 총 {len(all_results)}건 중 {len(final_results)}건의 핵심 자료 엄선 완료")

            # 검색 결과를 AI가 읽기 좋게 정리
            context_text = ""
            for idx, result in enumerate(final_results):
                # [수정] 내용 길이 제한: 각 자료당 600자까지만 읽도록 하여 전체 토큰 양을 조절
                content_preview = result['content'][:600] + "..." if len(result['content']) > 600 else result['content']
                context_text += f"[{idx + 1}] 내용: {content_preview}\n    출처: {result['url']}\n\n"

            status.update(label="📝 수집된 사료와 논문을 정독하고 비평문 작성 중...", state="running")
        except Exception as e:
            status.update(label="❌ 검색 실패", state="error")
            return f"검색 중 오류가 발생했습니다: {str(e)}"

    # (2) 답변 생성 단계 (지도 교수 페르소나 + 429/404 오류 방지 우회 로직)
    try:
        full_prompt = f"""
        당신은 역사학계에서 권위 있는 '지도 교수'입니다. 
        사용자는 대학원 진학을 희망하는 열정적인 학부생입니다.
        아래 [수집된 문헌]을 바탕으로 사용자의 [질문]에 대해 깊이 있는 학술적 답변을 제공하세요.

        [수집된 문헌]
        {context_text}

        [질문]
        {query}

        [답변 가이드라인]
        1. **통설과 쟁점 제시**: 단순히 사실만 나열하지 말고, 해당 주제에 대한 학계의 통설과 이견(쟁점)이 있다면 반드시 언급하세요.
        2. **엄격한 사료 비판**: '조선왕조실록' 등 1차 사료와 후대 연구(논문)를 구분하여 서술하세요.
        3. **논문 인용 강화**: 답변 도중 관련 논문이나 연구 성과가 있다면 적극적으로 인용하세요.
        4. **출처 명시**: 모든 주장에 대해 각주나 링크를 달아주세요. 형식: [자료명](URL)
        5. **교수적 제언**: 답변 마지막에는 더 찾아보면 좋을 연구 주제를 '교수의 코멘트'로 덧붙이세요.
        6. **블로그 배제**: 비전문적인 블로그 내용은 철저히 무시하세요.

        답변은 논문 형식으로 전문적이고 논리정연하게 작성하세요.
        """

        # [수정] 모델 연결 로직 강화: 404 오류(모델 없음) 원천 차단을 위한 전수 조사 리스트
        # 가능한 모든 모델명 조합을 하드코딩으로 넣어 하나라도 걸리게 함
        candidates = [
            # 1.5 Flash 계열 (최우선 - 속도/한도 유리)
            "gemini-1.5-flash",
            "gemini-1.5-flash-latest",
            "gemini-1.5-flash-001",
            "models/gemini-1.5-flash",
            "models/gemini-1.5-flash-latest",
            "models/gemini-1.5-flash-001",

            # 1.5 Pro 계열 (차선 - 성능 유리)
            "gemini-1.5-pro",
            "gemini-1.5-pro-latest",
            "gemini-1.5-pro-001",
            "models/gemini-1.5-pro",
            "models/gemini-1.5-pro-latest",
            "models/gemini-1.5-pro-001",

            # 1.0 Pro 및 구버전 계열 (최후의 수단)
            "gemini-1.0-pro",
            "models/gemini-1.0-pro",
            "gemini-pro",
            "models/gemini-pro"
        ]

        # API를 통해 실제 조회된 모델도 추가 (중복 방지)
        try:
            for m in genai.list_models():
                if 'generateContent' in m.supported_generation_methods:
                    if m.name not in candidates:
                        candidates.append(m.name)
        except:
            pass

        final_response = None
        last_error = None
        connected_model = None

        for model_name in candidates:
            try:
                # 모델 초기화 및 생성 시도
                model = genai.GenerativeModel(model_name)
                response = model.generate_content(full_prompt)
                final_response = response.text
                connected_model = model_name
                break  # 성공하면 루프 탈출
            except Exception as e:
                last_error = e
                # [중요] 404(Not Found)는 즉시 다음 모델 시도
                if "404" in str(e) or "not found" in str(e).lower():
                    continue
                # [중요] 429(Too Many Requests)는 20초 대기 후 재시도 (다음 모델로 넘어가거나 재시도)
                if "429" in str(e) or "quota" in str(e).lower():
                    time.sleep(20)
                    continue
                # 그 외 오류도 일단 무시하고 다음 후보 시도
                continue

        if final_response:
            # 디버깅용: 어떤 모델에 연결됐는지 로그 출력 (필요시 주석 해제)
            # print(f"Connected to: {connected_model}")
            return final_response
        else:
            return f"모든 모델 연결에 실패했습니다. API 키 상태를 확인해주세요. (마지막 오류: {str(last_error)})"

    except Exception as e:
        return f"답변 생성 중 오류가 발생했습니다: {str(e)}"


# 3. 채팅 인터페이스
if "messages" not in st.session_state:
    st.session_state["messages"] = [
        {"role": "assistant", "content": "자네 왔는가. 이번엔 어떤 주제를 깊이 있게 파고들어 볼 텐가? 논문과 사료를 바탕으로 엄밀하게 검토해 주겠네."}]

for msg in st.session_state.messages:
    st.chat_message(msg["role"]).write(msg["content"])

if prompt := st.chat_input("예: 1920년대 문화통치의 기만성에 대한 학계의 주요 쟁점을 알려주세요."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.chat_message("user").write(prompt)

    with st.chat_message("assistant"):
        # 에이전트 실행
        response_text = run_research(prompt)

        st.write(response_text)
        st.session_state.messages.append({"role": "assistant", "content": response_text})