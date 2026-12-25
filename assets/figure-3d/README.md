# 3D 피규어 이미지 7종

뮤대리가 만든 최종 7종(chihiro, chiikawa, gojo, goku, midoriya, reze, tanjiro)입니다.
GitHub 커넥터가 바이너리 업로드를 지원하지 않아 `.jpg.b64`(base64 텍스트)로 올렸습니다.
아래 명령으로 원래 jpg로 복원하세요.

```bash
cd assets/figure-3d
for f in *.jpg.b64; do base64 -d "$f" > "${f%.b64}"; done
```
