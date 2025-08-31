from flask import Flask, request, Response
import requests
import json
import ipaddress

app = Flask(__name__)

# --- 語言翻譯資源 ---
TRANSLATIONS = {
    'zh': {
        'title': "您的連線資訊",
        'header': "您的連線資訊",
        'ipv4_label': "IPv4 位址",
        'ipv6_label': "IPv6 位址",
        'country': "國家",
        'city': "城市",
        'region': "地區",
        'timezone': "時區",
        'isp': "ISP 業者",
        'org': "組織",
        'user_agent': "使用者代理",
        'error_api_query': "API 無法查詢此 IP 位址",
        'error_api_request': "API 請求失敗",
        'error_api_parse': "無法解析 API 的回應",
        'lang_en': "EN",
        'lang_zh': "中文"
    },
    'en': {
        'title': "Your Connection Information",
        'header': "Your Connection Information",
        'ipv4_label': "IPv4 Address",
        'ipv6_label': "IPv6 Address",
        'country': "Country",
        'city': "City",
        'region': "Region",
        'timezone': "Timezone",
        'isp': "ISP Provider",
        'org': "Organization",
        'user_agent': "User-Agent",
        'error_api_query': "API could not query this IP address",
        'error_api_request': "API request failed",
        'error_api_parse': "Could not parse API response",
        'lang_en': "EN",
        'lang_zh': "中文"
    }
}

def fetch_ip_details(ip_address, lang='zh'):
    """一個輔助函式，專門用來獲取並整理 IP 資訊。"""
    texts = TRANSLATIONS.get(lang, TRANSLATIONS['zh'])
    
    ip_type_label = texts['ipv4_label']
    try:
        ip_obj = ipaddress.ip_address(ip_address)
        if ip_obj.version == 6:
            ip_type_label = texts['ipv6_label']
    except ValueError:
        pass

    api_url = f"http://ip-api.com/json/{ip_address}?lang={lang}"
    
    try:
        response = requests.get(api_url, timeout=5)
        response.raise_for_status()
        api_data = response.json()

        if api_data.get('status') == 'success':
             display_data = {
                ip_type_label: api_data.get('query'),
                texts['country']: api_data.get('country'),
                texts['city']: api_data.get('city'),
                texts['region']: api_data.get('regionName'),
                texts['timezone']: api_data.get('timezone'),
                texts['isp']: api_data.get('isp'),
                texts['org']: api_data.get('org')
             }
             return display_data, None
        else:
             error_message = f"{texts['error_api_query']} ({ip_address})."
             return None, error_message

    except requests.exceptions.RequestException as e:
        return None, f"{texts['error_api_request']}: {e}"
    except json.JSONDecodeError:
        return None, texts['error_api_parse']

@app.route('/')
def main_route():
    # 優先使用 Cloudflare 提供的真實 IP 標頭 Cf-Connecting-Ip
    # 若無，則退回使用標準的 X-Forwarded-For
    real_ip = request.headers.get('Cf-Connecting-Ip', 
                request.headers.get('X-Forwarded-For', 
                    request.remote_addr)).split(',')[0].strip()
    
    user_agent_string = request.headers.get('User-Agent', '')
    is_curl = 'curl' in user_agent_string.lower()

    # 根據 User-Agent 決定處理流程
    if is_curl:
        # 如果是 curl，強制使用英文
        lang = 'en'
        texts = TRANSLATIONS['en']
        display_data, error_message = fetch_ip_details(real_ip, lang)
        
        if error_message:
            return Response(error_message + '\n', mimetype='text/plain; charset=utf-8')
        
        # 將 User-Agent 加入到要顯示的資料中
        display_data[texts['user_agent']] = user_agent_string
        
        # 為 CLI 使用者產生純文字輸出
        cli_output = []
        for key, value in display_data.items():
            if value: # 只顯示有值的欄位
                cli_output.append(f"{key}: {value}")
        return Response("\n".join(cli_output) + '\n', mimetype='text/plain; charset=utf-8')
    else:
        # 如果是瀏覽器，則根據 URL 參數決定語言
        lang = request.args.get('lang', 'zh')
        texts = TRANSLATIONS.get(lang, TRANSLATIONS['zh'])
        
        display_data, error_message = fetch_ip_details(real_ip, lang)
        
        table_rows_html = ''
        if error_message:
            table_rows_html = f'<tr><td colspan="2" class="error">{error_message}</td></tr>'
        else:
            # 將 User-Agent 加入到要顯示的資料中
            display_data[texts['user_agent']] = user_agent_string
            for key, value in display_data.items():
                display_value = value if value else 'N/A'
                table_rows_html += f'<tr><th>{key}</th><td>{display_value}</td></tr>'

        return f"""
        <!DOCTYPE html>
        <html lang="{lang}">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{texts['title']}</title>
            <style>
                @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;700&family=Roboto:wght@400;700&display=swap');
                body {{ font-family: 'Roboto', 'Noto Sans TC', sans-serif; background-color: #f0f2f5; color: #1c1e21; display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; padding: 1em; box-sizing: border-box; }}
                .container {{ background: #ffffff; padding: 2rem 2.5rem; border-radius: 12px; box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1); width: 100%; max-width: 700px; border: 1px solid #dddfe2; position: relative; }}
                .lang-switcher {{ position: absolute; top: 1.5rem; right: 2.5rem; font-size: 0.9em; }}
                .lang-switcher a {{ color: #606770; text-decoration: none; margin: 0 0.5em; }}
                .lang-switcher a.active {{ font-weight: 700; color: #1877f2; }}
                h1 {{ color: #1877f2; text-align: center; margin-top: 0; margin-bottom: 1.5rem; font-weight: 700; }}
                table {{ width: 100%; border-collapse: collapse; }}
                th, td {{ padding: 1rem; text-align: left; border-bottom: 1px solid #e9ebee; }}
                th {{ font-weight: 700; color: #606770; width: 35%; }}
                td {{ color: #1c1e21; word-break: break-all; }}
                tr:last-child th, tr:last-child td {{ border-bottom: none; }}
                tr:nth-child(even) {{ background-color: #f7f8fa; }}
                .error {{ color: #d9534f; font-weight: bold; text-align: center; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="lang-switcher">
                    <a href="?lang=zh" class="{'active' if lang == 'zh' else ''}">{texts['lang_zh']}</a> |
                    <a href="?lang=en" class="{'active' if lang == 'en' else ''}">{texts['lang_en']}</a>
                </div>
                <h1>{texts['header']}</h1>
                <table>
                    <tbody>
                        {table_rows_html}
                    </tbody>
                </table>
            </div>
        </body>
        </html>
        """
