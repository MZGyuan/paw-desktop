# Test Report

## 瀹為檯鎵ц缁撴灉锛?026-12-14锛屾湰鏈?Windows锛?

- 瑙ｉ噴鍣細`D:\python 3.13\python.exe`锛孭ython 3.13.17銆?
- 闅旂鐜锛歚modules\personal-notes\.venv`锛屽凡瀹為檯瀹夎椤圭洰渚濊禆鍜?pytest銆?
- 缂栬瘧锛歚.venv\Scripts\python.exe -m compileall -q app sdk`锛岄€氳繃锛坋xit 0锛夈€?
- 娴嬭瘯锛歚.venv\Scripts\python.exe -m pytest -q tests`锛?*4 passed, 1 warning in 1.17s**銆?
- 瑕嗙洊锛歁emos Bearer Token銆佸垎椤点€乣updateMask` 濂戠害锛涘綊妗ｅ唴瀹瑰搱甯屽幓閲嶅拰鍘嗗彶鐗堟湰锛涚‘瀹氭€т腑鏂囧懆鎶ユ潵婧愬紩鐢紱FastAPI health銆佸綊妗ｅ拰鐭ヨ瘑璧勪骇绔偣銆?
- warning锛欶astAPI/Starlette TestClient 渚濊禆灞傛姤鍛?`httpx` 鍏煎鎺ュ彛寮冪敤璀﹀憡锛涙祴璇曟湰韬€氳繃銆?
- FastAPI 鏈€灏?smoke锛氫娇鐢?`TestClient` 璁块棶 `/`锛涙渶缁堝璺戜腑纭銆?
- Memos 鍘熺敓杩愯楠岃瘉锛氬畼鏂?`memos_26.11.3_windows_amd64.zip` 鐨?SHA-256 涓庡畼鏂规竻鍗曞尮閰嶏紱瑙ｅ帇鐨?`memos.exe --help` 鎴愬姛锛涗娇鐢?`--addr 127.0.0.1 --port 5230 --data data/memos` 鍚姩鍚庯紝`http://127.0.0.1:5230/` 瀹炴祴杩斿洖 HTTP 200銆?

娴嬭瘯涓嶅皢 mock 娴嬭瘯绛夊悓浜庣湡瀹?Memos 娴嬭瘯銆?

娴嬭瘯绫诲埆锛?
- 鍗曞厓/濂戠害锛歁emos Bearer Token銆佸垎椤点€佹洿鏂版帺鐮侊紙HTTP mock锛夈€?
- 褰掓。锛氬唴瀹瑰搱甯屽幓閲嶃€佺増鏈巻鍙层€佽祫浜ф牎楠屻€?
- API锛欶astAPI 鍋ュ悍銆佸綊妗ｃ€佽祫浜х鐐癸紙mock adapter锛夈€?
- 鏈獙璇佺幇鍦鸿兘鍔涳細棣栨绠＄悊鍛樿处鎴峰悗鐨勭湡瀹?Bearer Token銆佺湡瀹炰腑鏂囩瑪璁板垱寤?璇诲彇銆佺湡瀹為檮浠?API銆佺湡瀹炲鍑鸿涓恒€?

## 鍙楁帶鐪熷疄楠岃瘉鑴氭湰

`scripts/live_memos_validation.py` 鍙細鍒涘缓涓€鏉?`PRIVATE` 鐨?`#paw-integration-test` 涓枃 Markdown 绗旇銆佹洿鏂拌绗旇涓€娆★紝骞朵笖鍙綊妗ｈ绗旇鍒?`data/live_test_archive/`銆傚畠涓嶄細鍒椾妇銆佸鍑烘垨鍒嗘瀽鐢ㄦ埛鐨勫叾浠栫瑪璁般€?

## 鐪熷疄 Memos API 闆嗘垚缁撴灉锛?026-12-14锛?

- PAT锛氬凡鐢辨湰鍦?`.env` 閰嶇疆锛涗粎妫€鏌ュ瓨鍦ㄦ€у拰 `memos_pat_` 鏍煎紡锛屾湭杈撳嚭鎴栬褰曚护鐗屽€笺€?
- Memos锛氭湰鍦板師鐢熷疄渚嬬増鏈?`26.11.3`锛岄€傞厤鍣ㄥ仴搴锋鏌ヤ负 reachable/compatible銆?
- 瀹炴祴绗旇锛歚nsSzTY24mcaU9P6qUWpJKP` 涓?`7XtKSUskvrx8t2Qv45E7V4` 鍧囦负鑴氭湰鍒涘缓鐨?`PRIVATE`銆乣#paw-integration-test` 涓枃 Markdown 娴嬭瘯绗旇銆?
- 瀹炴祴锛氬垱寤?鈫?API 璇诲彇 鈫?鏇存柊 鈫?涓や釜 Markdown/KnowledgeAsset 鍘嗗彶鐗堟湰褰掓。 鈫?妗ｆ瀹屾暣鎬ф鏌?鈫?鏃?LLM 鍥為【鏉ユ簮寮曠敤锛屽潎閫氳繃銆?
- 瀹炴祴闄勪欢锛氬湪绗旇 `7XtKSUskvrx8t2Qv45E7V4` 涓婂垱寤哄苟鍒楀嚭 `attachments/WfDcaHo6TPjbg6VLZnoKTr`锛屽唴瀹逛负鍥哄畾鏃犳晱鎰熸枃鏈紱鍒涘缓鍜屽叧鑱斿潎閫氳繃銆?
- 鑷姩鍖栧洖褰掞細鏂板闄勪欢鍒涘缓濂戠害鍚庯紝`tests/test_memos_adapter.py` 瀹炴祴 `1 passed`锛汸ython 缂栬瘧妫€鏌ラ€氳繃銆傛鍓嶅叏閲?mock/API 濂椾欢瀹炴祴 `4 passed, 1 warning`銆?

### 鏄庣‘鏈獙璇?鏈疄鐜?

- Memos `GetAttachment` 鍦?26.11.3 Proto 涓繑鍥為檮浠跺厓鏁版嵁锛宍content` 涓?input-only銆傚浐瀹氱増鏈檮浠跺瓧鑺備笅杞借矾鐢卞皻鏈湪鏈満鎴愬姛鏍搁獙锛屽洜姝?`download_attachment()` 鏄庣‘鎶涘嚭 `NotImplementedError`锛屼笉浼氭妸 JSON 鍏冩暟鎹鍐欎负闄勪欢鏂囦欢銆?
- 鍥犳锛岄檮浠跺師濮嬪瓧鑺備笅杞藉拰闄勪欢鐗╃悊鏂囦欢褰掓。浠嶄负鏈畬鎴愰」锛涘綋鍓嶅綊妗ｄ繚鐣欑瑪璁颁腑鐨勯檮浠惰祫婧愬悕锛屼絾涓嶅０绉板凡淇濆瓨闄勪欢瀛楄妭銆?

## 鎺堟潈瀹夊叏鏀跺彛鍥炲綊锛?026-12-15锛?

- 缂栬瘧锛歅ersonal Notes 涓?AI Research Studio 鐨?`compileall` 鍧囬€氳繃銆?
- Personal Notes 鍏ㄩ噺娴嬭瘯锛?*6 passed, 1 warning in 3.16s**銆?
- 鏂板/鏇存柊瑕嗙洊锛歰wner 绠＄悊浠ょ墝鎷掔粷銆佺煭鏃堕粯璁?grant TTL銆佹渶澶?TTL 鎷掔粷銆乁RL query 涓?grant 琚嫆缁濄€丅earer grant 璇诲彇銆侀敊璇秷璐硅€呮嫆缁濓紝浠ュ強鎺堟潈姝ｆ枃 SHA-256 涓庡綊妗ｈ祫浜?hash 涓€鑷淬€?
- 褰掓。杈圭晫妫€鏌ワ細鍘熺瑪璁颁互鎹㈣寮€澶存椂锛岃鍙栨湇鍔′粎绉婚櫎褰掓。鏍煎紡寮曞叆鐨勪竴涓垎闅旀崲琛岋紝姝ｆ枃鍙?SHA-256 淇濇寔涓€鑷淬€?
- 璀﹀憡浠嶄负涓婃父 FastAPI/Starlette TestClient 涓?httpx 鐨勫純鐢ㄨ鍛婏紱娴嬭瘯鏈け璐ャ€?
- 闅忓悗宸插畬鎴愰渶瑕佹柊 `PNS_OWNER_TOKEN` 閰嶇疆鐨勭湡瀹炲弻鏈嶅姟 localhost HTTP 澶嶉獙锛氱己澶?owner header 鍒涘缓 grant 杩斿洖 403锛涘垱寤虹殑 grant 鍖呭惈榛樿鍒版湡鏃堕棿锛泀uery 涓殑 grant 璇诲彇杩斿洖 401锛汢earer 璇诲彇鎴愬姛锛涜繑鍥炴鏂?SHA-256銆乤sset `content_hash` 涓?Research `source_content_sha256` 涓€鑷达紱鎾ら攢鍚庣洿鎺ヨ鍙栧拰 Research 閲嶅鍏ュ潎杩斿洖 403銆?
- 姝ゆ鐪熷疄鎺㈤拡瀹¤椤哄簭涓?`grant.created`銆佷袱娆?`grant.used`锛堢洿鎺ュ畬鏁存€ц鍙栧強 Research 瀵煎叆锛夈€乣grant.revoked`銆佷袱娆?`grant.denied`锛堟挙閿€鍚庣洿鎺ヨ鍙栧強 Research 閲嶅鍏ワ級銆傛祴璇?API 宸插仠姝紱Memos 鏈仠姝€