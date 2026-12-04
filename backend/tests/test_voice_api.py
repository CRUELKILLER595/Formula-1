import io

from flask import Flask
from api.voice import voice_bp


def make_app():
    app = Flask(__name__)
    app.register_blueprint(voice_bp)
    return app


def test_voice_health_lists_supported_languages():
    response = make_app().test_client().get('/api/voice/health')
    assert response.status_code == 200
    data = response.get_json()
    assert data['success'] is True
    assert set(data['languages']) == {'en-IN', 'hi-IN', 'kn-IN'}


def test_transcribe_requires_audio():
    response = make_app().test_client().post('/api/voice/transcribe', data={'language': 'en-IN'})
    assert response.status_code == 400


def test_transcribe_rejects_invalid_language():
    response = make_app().test_client().post(
        '/api/voice/transcribe',
        data={'language': 'fr-FR', 'audio': (io.BytesIO(b'voice'), 'voice.webm')},
        content_type='multipart/form-data',
    )
    assert response.status_code == 400


def test_speak_validates_text_and_language():
    client = make_app().test_client()
    empty = client.post('/api/voice/speak', json={'text': ' '})
    bad_language = client.post('/api/voice/speak', json={'text': 'hello', 'language': 'fr-FR'})
    too_long = client.post('/api/voice/speak', json={'text': 'x' * 4001, 'language': 'en-IN'})
    assert empty.status_code == 400
    assert bad_language.status_code == 400
    assert too_long.status_code == 400
