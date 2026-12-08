## Firebase 보안 규칙 (our-wedding-bf489)

- 이 앱의 Firestore 규칙은 결혼식 앱과 신혼집 앱이 **같이 쓰는 파일 하나**다.
- 원본은 비공개 저장소 `yongseok-mun/our-wedding-firebase`에 있다. 로컬 위치는 `~/our-wedding-firebase`.
- 규칙을 바꿀 때:
  - 그 저장소의 `firestore.rules`만 고친다.
  - 커밋한 뒤 `./deploy.sh`로만 배포한다.
  - 이 폴더에서 `firebase deploy`를 실행하지 않는다. 다른 앱의 규칙이 지워진다.
- 이 저장소는 GitHub Pages로 공개되므로 규칙 파일(허용 이메일 포함)은 여기에 커밋하지 않는다.
