# Python requests Kütüphanesi ile Web İsteği Atma - Adım Adım Kılavuz

Bu kılavuz, Python'un en popüler `requests` kütüphanesini kullanarak web istekleri atmak için adım adım bir rehber sunar.

## 1. Kütüphanenin Kurulumu

Öncelikle `requests` kütüphanesinin kurulu olduğundan emin olalım. Eğer henüz kurulu değilse, aşağıdaki komutla pip ile yükleyebilirsiniz:

```bash
pip install requests
```

## 2. Temel Import ve GET İsteği

Kütüphaneyi Python koduna import edip temel bir GET isteği Atalım:

```python
import requests

# GET isteği atmak
response = requests.get('https://api.github.com')

# Yanıtın durum kodunu kontrol etme
print(f"Status Code: {response.status_code}")

# Yanıtın body'sini (JSON formatında) okuma
if response.status_code == 200:
    data = response.json()
    print(f"GitHub API yanıtı: {data}")
```

## 3. POST İsteği ile Veri Gönderme

POST isteği gövdesi (body) ile veri göndermek:

```python
import requests
import json

# POST isteği ile veri gönderme
payload = {
    'title': 'Yeni Issue',
    'body': 'Bu bir test isteğidir.',
    'labels': ['test', 'automation']
}

response = requests.post(
    'https://api.github.com/repos/octocat/Hello-World/issues',
    json=payload,
    headers={'Authorization': 'token YOUR_GITHUB_TOKEN'}
)

print(f"Status: {response.status_code}")
print(f"Yanıt: {response.json()}")
```

## 4. İstek Parametreleri ve Header'lar

Farklı header'lar ve parametreler ile isteği özelleştirme:

```python
import requests

# Query parametreleri ile GET isteği
params = {'search': 'python', 'language': 'python'}
response = requests.get(
    'https://httpbin.org/get',
    params=params
)

print(f"URL with params: {response.url}")
print(f"Status: {response.status_code}")

# Özelleştirilmiş header'lar
headers = {
    'User-Agent': 'MyPythonApp/1.0',
    'Accept': 'application/json'
}
response = requests.get('https://httpbin.org/headers', headers=headers)
print(response.json())
```

## 5. Hata Yönetimi ve Timeout

İsteklerde zaman aşımı (timeout) ayarlamak ve hataları yönetmek:

```python
import requests

try:
    # 5 saniye timeout ile istekte bulun
    response = requests.get('https://httpbin.org/delay/5', timeout=5)
    print(f"Başarılı: {response.status_code}")
except requests.exceptions.Timeout:
    print("İstek zaman aşımına uğradı!")
except requests.exceptions.ConnectionError:
    print("Bağlantı hatası!")
except requests.exceptions.RequestException as e:
    print(f"Beklenmedik hata: {e}")
```

## 6. Yanıt Nesnesi Özellikleri

`response` objesi hakkındabilgi almak:

```python
import requests

response = requests.get('https://httpbin.org/get')

# Status code
print(f"Durum: {response.status_code}")

# Başlıklar
print(f"Content-Type: {response.headers.get('Content-Type')}")

# İçerik türüne göre erişim
if response.headers.get('Content-Type', '').startswith('application/json'):
    data = response.json()
    print(f"JSON verisi: {data}")
else:
    print(f"Metin içeriği: {response.text[:200]}")

# İstek bilgileri
print(f"Kullanılan HTTP metodu: {response.request.method}")
print(f"İstek URL: {response.request.url}")
```

## 7. İleri Seviye Kullanım örnekleri

### Oturum (Session) Kullanımı

Tek bir sunucuya yapılan birden fazla istekte performans için session kullanımı:

```python
import requests

# Session oluştur
session = requests.Session()

# Header'ları session'a ekle
session.headers.update({'User-Agent': 'MyApp/1.0'})

# Çoklu istekler
response1 = session.get('https://httpbin.org/headers')
response2 = session.get('https://httpbin.org/cookies')

print(f"Session headers: {response1.json()}")
```

### SSL Sertifika Kontrolünü Devre Dışı Bırakma

Geliştirme amaçlı self-signed sertifikalarla çalışırken:

```python
import requests

# SSL doğrulamayı atla (GELİŞTİRME AMAÇLI!)
response = requests.get('https://self-signed.badssl.com', verify=False)
print(f"Status: {response.status_code}")
```

## 8. İndirilen Dosyalar

URL'den dosya indirme:

```python
import requests

# Dosya indirme
response = requests.get('https://example.com/large-file.zip', stream=True)

with open('large-file.zip', 'wb') as f:
    for chunk in response.iter_content(chunk_size=8192):
        if chunk:  # filter out keep-alive chunks
            f.write(chunk)

print("Dosya başarıyla indirildi!")
```

## 9. Modern Best Practices (En Güncel)

### 1. En güncel sürümü kullanın

```bash
pip install --upgrade requests
```

### 2. Timeout her zaman belirleyin

Başka bir isteğe geçmeden önce zaman aşımı ayarlamak, uygulamanın donmasını engeller.

### 3. İstekleri.validate ve raise_for_status()

```python
response = requests.get('https://api.example.com/data')
response.raise_for_status()  # 4xx ve 5xx hatalarını istisraise_for_status()lersin
```

### 4. Response encoding'ınıручavez et

```python
response.encoding = 'utf-8'  # Manuel encoding belirleme
text = response.text
```

### 5. Connection pooling ile performans

Aynı session'ı kullanarak TCP bağlantıların yeniden kullanılmasını sağlayın.

---

## Özet: En Temel Kod Şablonu

```python
import requests

def fetch_data(url):
    """Belirtilen URL'den JSON verisi çeker."""
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()  # Hata durumunda istisleme
        return response.json()
    except requests.exceptions.HTTPError as http_err:
        print(f"HTTP hatası: {http_err}")
    except requests.exceptions.ConnectionError:
        print("Bağlantı kurulamadı")
    except requests.exceptions.Timeout:
        print("İstek zaman aşı")
    except Exception as err:
        print(f"Beklenmedik hata: {err}")
    return None

# Kullanım
data = fetch_data('https://api.github.com/users/octocat')
if data:
    print(f"Kullanıcı adı: {data.get('login')}")
```

Bu kılavuz, `requests` kütüphanesinin en temel ve en sık kullanılan özelliklerini kapsamakta. Her senaryonuza en uygun olanları seçip projelerinize entegre edebilirsiniz!

---

**Ekstra Kaynaklar:**
- [Requests Documentation (Resmi)](https://docs.python-requests.org/)
- [Real Python: Guide to Requests](https://realpython.com/python-requests/)
- [HTTP Bin - Test API](https://httpbin.org/)