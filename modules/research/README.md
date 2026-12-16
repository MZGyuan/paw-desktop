# AI Research Studio 0.1.0

鏈湴浼樺厛銆佽瘉鎹彲杩芥函鐨?PAW 鐮旂┒妯″潡 MVP銆傞粯璁や笉璋冪敤浠樿垂妯″瀷銆佷笉涓婁紶涓汉鏁版嵁锛屾湇鍔￠粯璁ゅ彧缁戝畾 `127.0.0.1`銆?

## 鍚姩
```powershell
cd modules\research
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup.ps1
.\scripts\run.ps1
```
璁块棶 `http://127.0.0.1:7861`锛汷penAPI 鏂囨。涓?`http://127.0.0.1:7861/api/docs`銆?

鑻ヤ緷璧栦笅杞借缃戠粶/浠ｇ悊闃绘柇锛屾牳蹇?SQLite 宸ヤ綔娴佷粛鍙€氳繃 `tests\test_core.py` 鍦ㄦ爣鍑嗗簱鐜娴嬭瘯锛沇eb API 闇€瑕佹垚鍔熸墽琛?setup銆?

## 褰撳墠鑳藉姏
- 涓婚銆佽繍琛屻€佹枃妗ｃ€佹姤鍛娿€佷簨浠剁殑 SQLite 鎸佷箙鍖栦笌 FTS5 绱㈠紩銆?
- 鍘熷瀛楄妭淇濆瓨銆丼HA-256 鐗╃悊鍘婚噸銆佺浉瀵硅矾寰勪笌鎶ュ憡鐗堟湰淇濈暀銆?
- 鍚庡彴纭畾鎬у垵濮?澧為噺鐮旂┒杩愯銆佸彇娑堣姹備笌鍙仮澶?checkpoint 瀛楁銆?
- Markdown 纭畾鎬?digest锛屾墍鏈夊紩鐢ㄥ搴旀湰鍦拌瘉鎹?ID锛涗笉鎶婅鍒掓垨鎼滅储鎽樿浼涓哄閮ㄤ簨瀹炪€?
- FastAPI REST API銆佺畝娲佷腑鏂囨湰鍦伴〉闈€丳ython SDK銆丳AW manifest銆佺煡璇嗚祫浜у厓鏁版嵁鎺ュ彛銆?
- 鍙€氳繃 Personal Notes Studio 鐨勫崟璧勪骇銆佹樉寮忔巿鏉?grant 瀵煎叆鏈湴涓汉绗旇涓虹爺绌惰瘉鎹紱grant 浠呴€氳繃 Bearer 璇锋眰澶寸敤浜庢湰娆℃媺鍙栵紝Research 浼氭牎楠?Personal Notes 杩斿洖鐨?SHA-256 骞朵繚瀛樻潵婧愬唴瀹瑰搱甯屻€傞粯璁や笉璇诲彇浠讳綍涓汉绗旇锛屼篃涓嶄細瑙﹀彂缃戠粶閲囬泦鎴栧閮?AI銆?

缃戠粶閲囬泦銆丷SS銆丱penAlex/Crossref/arXiv銆丏DGS銆丳DF/缃戦〉鎶藉彇涓?LLM Provider 鍧囦负涓嬩竴灏忕増鏈殑鍙浛鎹㈤€傞厤鍣ㄦ帴鍙ｇ洰鏍囷紱鏈鏈湪鏈獙璇佺綉缁滄潯浠朵笅浼€犲畠浠殑瀹屾垚鐘舵€併€?
