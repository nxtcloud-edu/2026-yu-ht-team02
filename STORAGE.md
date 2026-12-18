# 스토리지 서버

제품 이미지와 웹(three.js)용 3D 오브젝트를 빠르게 전달하는 정적 파일 서버입니다. AWS EC2 한 대에서 nginx가 읽기 전용으로 서빙합니다.
접속 정보는 `.env`의 `SKINARY_STORAGE_*` 값에 있습니다(견본은 `.env.example`). 이 문서에는 비밀 값(키 파일 내용, 비밀번호)을 적지 않습니다.

## 한눈에 보기

| 항목 | 값 |
|---|---|
| 용도 | 제품 이미지, three.js용 3D 에셋(`.glb`, `.gltf`, `.ktx2` 등) |
| 서버 | AWS EC2 `t3.small`, 가용 영역 `ap-northeast-2a`(서울) |
| OS | Ubuntu 26.04 LTS (x86_64), 2 vCPU, RAM 약 1.9GB |
| 디스크 | EBS 15GB (루트 볼륨 하나, 설정 당시 사용 2.3GB) |
| 주소(IP) | `13.125.243.138` |
| 접속 방식 | SSH 사용자 `ubuntu`, 키 파일 `kp-skinary.pem` |
| 웹 서버 | nginx 1.28 (HTTP 80번만 엽니다. HTTPS 없음) |
| 공개 주소 | `http://13.125.243.138/` |
| 상태 확인 | `http://13.125.243.138/healthz` (200, `ok`) |

## `.env` 항목

| 키 | 값 | 뜻 |
|---|---|---|
| `SKINARY_STORAGE_HOST` | `13.125.243.138` | 서버 IP |
| `SKINARY_STORAGE_USER` | `ubuntu` | SSH 사용자 |
| `SKINARY_STORAGE_KEY` | `kp-skinary.pem` | 키 파일 경로. 상대 경로는 프로젝트 폴더 기준 |
| `SKINARY_STORAGE_BASE_URL` | `http://13.125.243.138` | 공개 주소(뒤에 `/`를 붙이지 않음) |
| `SKINARY_STORAGE_IMAGE_DIR` | `/srv/storage/images/products` | 서버 안의 제품 이미지 폴더 |
| `SKINARY_STORAGE_MODEL_DIR` | `/srv/storage/models` | 서버 안의 3D 에셋 폴더 |

`.env`와 `*.pem`은 `.gitignore`에 있어 git에 올라가지 않습니다. 키 파일 권한은 `600`이어야 SSH가 받아 줍니다(`chmod 600 kp-skinary.pem`).

## 폴더와 주소

```
/srv/storage/                        (소유: ubuntu, nginx는 읽기만)
├── images/products/{id}.jpg         제품 이미지. id는 DB의 app.products.id
└── models/                          3D 에셋. {id}.glb 200개와 manifest.json
```

| 종류 | 서버 경로 | 공개 주소 |
|---|---|---|
| 제품 이미지 | `/srv/storage/images/products/30.jpg` | `http://13.125.243.138/images/products/30.jpg` |
| 3D 모델 | `/srv/storage/models/이름.glb` | `http://13.125.243.138/models/이름.glb` |

현재 내용: 제품 이미지 200장(30~229번, 모두 720×720 JPEG, 약 16MB). 3D 모델 200개(`{id}.glb`, 약 8.5MB)가 있습니다.

3D 모델은 제품 사진을 참고해 만든 로우폴리 모델입니다. `tools/generate_models.py`가 DB와 제품 이미지를 읽어 종류(튜브/병/펌프/드롭퍼/단지/파우치/선스틱 등)별 모양과 사진의 색으로 `.glb`를 만들고, `models/manifest.json`에 종류·색·삼각형 수·주소를 적습니다. 다시 만들려면 가상환경에서 `python tools/generate_models.py --upload`를 실행합니다(파일 크기는 최대 약 61KB, 삼각형은 최대 668개).
DB의 `app.products.photo`에는 이 이미지의 전체 주소(`http://13.125.243.138/images/products/{id}.jpg`)가 들어 있습니다. 서버 IP를 바꾸면 이 값 200개도 같이 바꿔야 합니다.

## 접속과 업로드

쓰기는 SSH로만 합니다. 서버는 `GET`, `HEAD`, `OPTIONS`만 받고 `PUT`, `POST` 등은 405로 거절하므로 외부에서 업로드할 수 없습니다.

```sh
# .env의 값을 읽어 둔다
set -a; . ./.env; set +a

# 접속
ssh -i "$SKINARY_STORAGE_KEY" "$SKINARY_STORAGE_USER@$SKINARY_STORAGE_HOST"

# 이미지 올리기 (폴더째, 바뀐 것만 전송)
rsync -az -e "ssh -i $SKINARY_STORAGE_KEY" ./로컬폴더/ \
  "$SKINARY_STORAGE_USER@$SKINARY_STORAGE_HOST:$SKINARY_STORAGE_IMAGE_DIR/"

# 3D 에셋 올리기
rsync -az -e "ssh -i $SKINARY_STORAGE_KEY" ./models/ \
  "$SKINARY_STORAGE_USER@$SKINARY_STORAGE_HOST:$SKINARY_STORAGE_MODEL_DIR/"

# 올린 파일 확인
curl -I "$SKINARY_STORAGE_BASE_URL/images/products/30.jpg"
```

SSH 22번 포트가 안 나가는 네트워크(학교, 기관 등)에서는 접속되지 않습니다. 다른 네트워크(휴대폰 핫스팟 등)를 쓰세요.

## 서버 설정 (nginx)

배포된 파일을 그대로 옮긴 것입니다. 바꿀 때는 서버에서 고친 뒤 `sudo nginx -t && sudo systemctl reload nginx`로 반영합니다.

- 위치 1: `/etc/nginx/conf.d/00-storage-http.conf` (MIME 타입, 캐시 규칙, 압축, 요청 제한)
- 위치 2: `/etc/nginx/sites-available/storage` (사이트 본체. `sites-enabled/storage`로 연결됨)

동작 요약:
- **MIME:** `.glb`는 `model/gltf-binary`, `.gltf`는 `model/gltf+json`, `.ktx2`는 `image/ktx2` 등으로 보냅니다.
- **CORS:** `Access-Control-Allow-Origin: *`로 열어 다른 사이트의 three.js가 불러올 수 있습니다. `Range` 요청(분할 다운로드)과 `OPTIONS` preflight도 받습니다.
- **캐시:** 기본은 1일(`max-age=86400`)에 `ETag` 재검증입니다. 파일명에 해시가 붙은 것(예: `model.0123abcd9.glb`)은 1년 `immutable`입니다. 같은 이름으로 내용을 바꾸는 파일은 해시 이름을 쓰지 않는 편이 안전합니다.
- **압축:** `.gltf`, `.json`, `.obj`, `.svg` 같은 텍스트 계열만 gzip. 이미 압축된 `jpg`, `png`, `webp`, `glb`, `ktx2`는 압축하지 않습니다.
- **보호:** 디렉터리 목록 없음, 점으로 시작하는 파일 404, 초당 60요청(버스트 200) 제한.

### `/etc/nginx/conf.d/00-storage-http.conf`

```nginx
types {
    model/gltf-binary   glb;
    model/gltf+json     gltf;
    image/ktx2          ktx2;
    image/vnd.radiance  hdr;
    application/octet-stream drc;
    model/obj           obj;
    model/mtl           mtl;
}

# 확장자별 캐시. 이름에 해시(8자 이상 16진수)가 붙은 파일은 내용이 바뀌지 않으므로 1년 immutable.
# 그 외는 파일명이 같아도 내용이 바뀔 수 있으니 1일 + 재검증(ETag).
map $uri $storage_cache {
    default                                                          "";
    "~*\.[0-9a-f]{8,}\.(jpe?g|png|webp|avif|glb|gltf|bin|ktx2|hdr|drc|wasm)$"   "public, max-age=31536000, immutable";
    "~*\.(jpe?g|png|webp|avif|svg|glb|gltf|bin|ktx2|hdr|drc|obj|mtl|wasm)$"      "public, max-age=86400, stale-while-revalidate=604800";
}

# 압축: 텍스트 계열과 비압축 3D 데이터만. jpg/png/webp/ktx2는 이미 압축돼 있어 제외.
gzip_vary on;
gzip_comp_level 5;
gzip_min_length 1024;
gzip_proxied any;
gzip_types application/json model/gltf+json model/gltf-binary application/octet-stream
           model/obj model/mtl image/svg+xml text/plain application/wasm;

open_file_cache max=2000 inactive=60s;
open_file_cache_valid 60s;
open_file_cache_errors on;
limit_req_zone $binary_remote_addr zone=storage_req:10m rate=60r/s;
```

### `/etc/nginx/sites-available/storage`

```nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;

    root /srv/storage;
    server_tokens off;
    autoindex off;
    sendfile on;
    tcp_nopush on;
    etag on;

    # 읽기 전용
    if ($request_method !~ ^(GET|HEAD|OPTIONS)$) { return 405; }

    # 웹(three.js, fetch/XHR, 텍스처 로더)에서 다른 출처로 불러올 수 있게 한다. 공개 에셋이라 * 허용.
    add_header Access-Control-Allow-Origin "*" always;
    add_header Access-Control-Allow-Methods "GET, HEAD, OPTIONS" always;
    add_header Access-Control-Allow-Headers "Range, If-None-Match, If-Modified-Since, Content-Type" always;
    add_header Access-Control-Expose-Headers "Content-Length, Content-Range, Accept-Ranges, ETag, Last-Modified" always;
    add_header Cross-Origin-Resource-Policy "cross-origin" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Cache-Control $storage_cache;

    limit_req zone=storage_req burst=200 nodelay;

    location = /healthz { access_log off; default_type text/plain; return 200 "ok\n"; }
    location = / { default_type text/plain; return 200 "skinary storage\n"; }

    # 점으로 시작하는 파일 숨김
    location ~ /\. { return 404; }

    # CORS preflight
    location / {
        if ($request_method = OPTIONS) {
            add_header Access-Control-Allow-Origin "*" always;
            add_header Access-Control-Allow-Methods "GET, HEAD, OPTIONS" always;
            add_header Access-Control-Allow-Headers "Range, If-None-Match, If-Modified-Since, Content-Type" always;
            add_header Access-Control-Max-Age 86400 always;
            add_header Content-Length 0;
            return 204;
        }
        try_files $uri =404;
    }
}
```

## 운영 명령 (서버 안에서)

```sh
sudo systemctl status nginx          # 상태
sudo nginx -t                        # 설정 검사
sudo systemctl reload nginx          # 설정 반영(끊김 없음)
sudo tail -f /var/log/nginx/access.log /var/log/nginx/error.log
df -h /srv/storage                   # 디스크 사용량
ls /srv/storage/images/products | wc -l
```

## 알아둘 점과 한계

- **HTTPS가 없습니다.** 도메인과 인증서가 없어 HTTP만 열려 있습니다. 프런트가 HTTPS 페이지이면 브라우저가 이 HTTP 에셋을 막습니다(mixed content). 해결하려면 도메인을 붙여 인증서(Let's Encrypt)를 받거나 CloudFront 같은 앞단을 둡니다.
- **IP가 바뀔 수 있습니다.** Elastic IP를 붙이지 않았다면 인스턴스를 중지했다 켤 때 공인 IP가 바뀝니다. 그러면 `.env`, 이 문서, DB의 `photo` 주소가 모두 틀려집니다. Elastic IP나 도메인을 권장합니다. (재부팅은 IP가 유지됩니다.)
- **디스크가 작습니다.** 15GB 하나뿐이라, 큰 3D 모델이 많아지면 EBS를 늘려야 합니다. 이미지는 EC2에서만 저장됩니다. 인스턴스를 종료(terminate)하면 같이 사라지므로 중요한 원본은 따로 보관하세요. 중지(stop)는 데이터가 남습니다.
- **보안 그룹.** 80번이 외부에 열려 있고, SSH 22번도 접속하는 쪽 IP를 허용해야 합니다. 서버 방화벽(`ufw`)은 꺼져 있고 보안 그룹으로만 제어합니다. 학생 계정(IAM 사용자 `2025100160`)은 `ec2:DescribeInstances` 등이 정책으로 막혀 있어 CLI로 인스턴스를 조회할 수 없습니다. 보안 그룹 변경은 EC2 콘솔에서 하세요.
- **CORS는 전체 허용입니다.** 공개 에셋이라는 전제입니다. 특정 사이트만 허용하려면 `Access-Control-Allow-Origin` 값을 바꿉니다.
- **이미지 저작권.** 제품 이미지는 화해에 올라온 각 브랜드 제품 사진을 내려받아 올린 것입니다. 외부에 공개하는 서비스에 쓰기 전에 사용 권한을 확인하세요.
- **S3는 쓰지 않습니다.** 이 계정은 `StudentSelfManagement` 정책의 명시적 거부로 S3 버킷(`skinary-s3-093356173512-ap-northeast-2-an`)에 쓸 수 없어서 EC2에 저장하는 방식으로 정했습니다.

## 처음부터 다시 만들 때

새 인스턴스(Ubuntu)에서 아래 순서로 같은 상태를 만듭니다.

1. nginx 설치: `sudo apt-get install -y nginx`
2. 폴더 생성: `sudo mkdir -p /srv/storage/images/products /srv/storage/models && sudo chown -R ubuntu:ubuntu /srv/storage`
3. 위 두 설정 파일을 같은 위치에 만들고 `sudo ln -sf /etc/nginx/sites-available/storage /etc/nginx/sites-enabled/storage`, `sudo rm -f /etc/nginx/sites-enabled/default`
4. `sudo nginx -t && sudo systemctl enable --now nginx`
5. 보안 그룹에서 80번(HTTP)과 22번(SSH, 내 IP)을 허용
6. 이미지를 `rsync`로 올리고 `.env`와 DB의 `photo` 주소를 새 IP로 바꿉니다.

참고: Ubuntu 기본 `nginx.conf`에 이미 `gzip on;`이 있어서 위 설정에는 `gzip on;`을 넣지 않았습니다(중복하면 `nginx -t`가 실패합니다).
