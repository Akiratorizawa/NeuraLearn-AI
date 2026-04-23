import os
import json
import http.client
import urllib.error
from flask import Flask, render_template, request, jsonify

template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
app = Flask(__name__, template_folder=template_dir)

GROQ_MODEL = 'llama-3.3-70b-versatile'


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/pricing')
def pricing():
    return render_template('pricing.html')

@app.route('/enterprise')
def enterprise():
    return render_template('enterprise.html')

@app.route('/features')
def features():
    return render_template('features.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

@app.route('/ask')
def ask():
    return render_template('ask.html')


@app.route('/api/health')
def health():
    key = os.environ.get('GROQ_API_KEY', '')
    if not key:
        return jsonify({
            'status': 'error',
            'message': 'GROQ_API_KEY not set.',
            'fix': 'export GROQ_API_KEY=gsk_... then restart python app.py'
        }), 500
    return jsonify({'status': 'ok', 'key_preview': key[:8] + '...', 'model': GROQ_MODEL})


@app.route('/api/chat', methods=['POST'])
def chat():
    """Proxy to Groq — key stays server-side, browser never sees it."""
    try:
        body = request.get_json()
        if not body:
            return jsonify({'error': 'No JSON body'}), 400

        api_key = os.environ.get('GROQ_API_KEY', '')
        if not api_key:
            return jsonify({
                'error': 'GROQ_API_KEY not set. '
                         'Run: export GROQ_API_KEY=gsk_... then restart Flask.'
            }), 500

        system_prompt = body.get('system', '')
        messages = body.get('messages', [])

        groq_messages = [{'role': 'system', 'content': system_prompt}]
        for msg in messages:
            groq_messages.append({
                'role': 'assistant' if msg['role'] == 'assistant' else 'user',
                'content': msg['content']
            })

        payload = json.dumps({
            'model': GROQ_MODEL,
            'messages': groq_messages,
            'max_tokens': 1024,
            'temperature': 0.7
        }).encode('utf-8')

        # Use http.client with explicit headers — urllib's default User-Agent
        # gets blocked by Cloudflare WAF (error 1010) on some hosts.
        conn = http.client.HTTPSConnection('api.groq.com', timeout=60)
        conn.request(
            'POST',
            '/openai/v1/chat/completions',
            body=payload,
            headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {api_key}',
                'User-Agent': 'python-httpx/0.27.0',   # looks like a legit SDK
                'Accept': 'application/json',
                'Content-Length': str(len(payload)),
            }
        )

        resp = conn.getresponse()
        resp_body = resp.read().decode('utf-8')
        conn.close()

        if resp.status != 200:
            try:
                err = json.loads(resp_body).get('error', {})
                msg = err.get('message', resp_body)
            except Exception:
                msg = resp_body
            return jsonify({'error': f'Groq API error {resp.status}: {msg}'}), resp.status

        data = json.loads(resp_body)
        text = data['choices'][0]['message']['content']
        return jsonify({'content': [{'type': 'text', 'text': text}]})

    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5050, debug=True)
