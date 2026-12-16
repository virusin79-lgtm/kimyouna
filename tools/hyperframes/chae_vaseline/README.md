# 채령 바세린 쇼츠 · HyperFrames 그래픽 레이어

제목띠·자막·제품 칩·중간 좋아요·끝 구독/팔로우 버튼을 HTML(GSAP)로 그려서 영상 위에 렌더합니다.

## 준비 (assets/ 는 저장소에 넣지 않음)
```bash
mkdir -p assets
# 영상 띠: 샘플03에서 가운데 영상 부분만 잘라냄 (소리 포함)
ffmpeg -i 샘플03.mp4 -vf "crop=1080:916:0:504" -c:v libx264 -crf 16 -c:a aac -b:a 192k assets/band.mp4
# 글꼴·GSAP (npm)
npm i pretendard gsap
cp node_modules/gsap/dist/gsap.min.js assets/
cp node_modules/pretendard/dist/web/static/woff2/Pretendard-{Black,ExtraBold,Bold,SemiBold}.woff2 assets/
# 탭 효과음
ffmpeg -f lavfi -i "sine=f=880:d=0.12" -f lavfi -i "sine=f=1320:d=0.12" -filter_complex "[0]afade=t=out:st=0.02:d=0.1[a];[1]adelay=60|60,afade=t=out:st=0.08:d=0.1[b];[a][b]amix=2:normalize=0,volume=0.6" assets/tap.wav
```
전체 작업 폴더(assets 포함)는 프로젝트 파일 `shorts/하이퍼프레임/채령_바세린/` 에 있습니다.

## 렌더
```bash
npx hyperframes render -q delivery -o yt.mp4 --variables '{"platform":"yt"}'   # 유튜브: 구독·좋아요·알림
npx hyperframes render -q delivery -o tt.mp4 --variables '{"platform":"tt"}'   # 틱톡: 팔로우·하트·공유
```
자막 시간은 index.html 의 `.cap` 요소 `data-start`/`data-duration` 으로 바꿉니다. 내레이션 자막은 `cap narr`(금색).
