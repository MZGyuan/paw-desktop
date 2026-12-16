# Personal Notes Studio V0.1.0

鏈湴浼樺厛鐨?PAW 涓汉鐭ヨ瘑妯″潡銆傛棩甯稿啓浣滀娇鐢ㄤ笂娓?**Memos 26.11.3**锛涙湰椤圭洰鍙ˉ鍏呭彈鐗堟湰绾︽潫鐨?REST 閫傞厤銆佸崟鍚戜究鎼哄綊妗ｃ€佺煡璇嗚祫浜с€佺‘瀹氭€у懆鏈熷洖椤俱€佺淮鎶?API 鍜?Python SDK銆?

## 鍚姩锛圵indows锛?

```powershell
cd modules\personal-notes
Set-ExecutionPolicy -Scope Process Bypass
# 鍏堝惎鍔ㄩ」鐩唴銆佸凡鏍￠獙 SHA-256 鐨?Memos 鍘熺敓浜岃繘鍒?
.\scripts\start-memos.ps1
# 璁块棶 http://127.0.0.1:5230 骞惰嚜琛屽垱寤洪涓鐞嗗憳璐︽埛
.\scripts\setup.ps1 -PythonExe 'D:\python 3.13\python.exe'
Copy-Item .env.example .env
# 鍦?.env 濉啓鏈満 Memos Bearer Token锛涗护鐗屼笉鎻愪氦鍒?Git
.\scripts\run.ps1
```

涓汉绗旇鎵╁睍鐣岄潰/API锛歚http://127.0.0.1:7863/`锛屾枃妗ｏ細`http://127.0.0.1:7863/api/docs`銆侻emos 鍦板潃鐢?`.env` 鐨?`MEMOS_BASE_URL` 閰嶇疆锛堥粯璁?`http://127.0.0.1:5230`锛夈€傛湰椤圭洰鎷掔粷闈?localhost 缁戝畾銆?

## 鏍稿績杈圭晫

- 涓嶉噸閫犵紪杈戝櫒锛涘湪 Memos 涓垱寤恒€佺紪杈戙€佹悳绱€佷娇鐢?Markdown銆佹爣绛俱€佹椂闂寸嚎鍜岄檮浠躲€?
- Memos 鏄彲缂栬緫绗旇涓绘簮锛沗data/archive/` 鏄?*鍗曞悜**鍙惡甯︽。妗堬紝缁濅笉鍐欏洖銆佷笉鑷姩鎭㈠鍒犻櫎绗旇銆?
- 榛樿涓嶈皟鐢?LLM/浠樿垂 API锛屼篃涓嶄細鍚戝閮ㄦā鍨嬩紶杈撶瑪璁帮紱纭畾鎬у懆鎶ュ彲绂荤嚎鐢熸垚銆?
- 閫傞厤鍣ㄤ笉璁块棶 Memos 鍐呴儴 SQLite銆侫PI 鐗堟湰鍥哄畾涓?26.11.3锛屽仴搴锋鏌ユ姤鍛婁笉鍏煎鐗堟湰銆?
- 宸查獙璇?API 闄勪欢鍒涘缓鍙婂叾涓庣瑪璁扮殑鍏宠仈銆傞檮浠跺師濮嬪瓧鑺備笅杞藉湪鍥哄畾鐗堟湰璺敱瀹屾垚鏍搁獙鍓嶄細瀹夊叏鎷掔粷锛涗笉浼氬皢闄勪欢鍏冩暟鎹浣滀负鏂囦欢淇濆瓨銆?

## 娴嬭瘯

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

娴嬭瘯鍏ㄧ敤 HTTP mock 鍜屼复鏃剁洰褰曪紱涓嶈姹?Memos/Docker/缃戠粶/浠樿垂妯″瀷銆侻emos Windows 浜岃繘鍒跺凡涓嬭浇銆佹牎楠屽拰楠岃瘉骞堕€氳繃 `--help` 楠岃瘉锛涚湡瀹?API/闄勪欢绔埌绔祴璇曢渶瑕佸厛鐢辩敤鎴峰畬鎴愭湰鍦伴涓处鎴峰垵濮嬪寲銆