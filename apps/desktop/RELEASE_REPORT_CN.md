# PAW V0.1.1 Alpha 缁存姢鍙戝竷鎶ュ憡

鍙戝竷鏃ユ湡锛?026-12-15锛圵indows 鏈満锛?

## 搴旂敤浣嶇疆涓庡惎鍔?

- 搴旂敤婧愮爜锛歚apps\desktop`
- 妗岄潰蹇嵎鏂瑰紡锛歚C:\Users\MZG\Desktop\PAW V0.1 Alpha.lnk`
- 鏃ュ父鍚姩锛氬弻鍑绘闈㈠揩鎹锋柟寮忋€?
- 鍥惧舰绐楀彛锛氫紭鍏堜娇鐢?PyWebView锛涘綋鍓嶇幆澧冩湭瀹夎 PyWebView锛屼娇鐢?Microsoft Edge `--app` 鐙珛搴旂敤绐楀彛 fallback銆傛棩甯镐娇鐢ㄤ笉闇€瑕?VS Code銆丆line銆丆MD 鎴?PowerShell銆?
- 鏈湴 Hub 鍦板潃锛歚http://127.0.0.1:7870`锛堜粎渚涚▼搴忓唴閮?鏁呴殰鎺掓煡浣跨敤锛夈€?

## 瀹為檯鍙敤鍔熻兘

- 涓枃瀵艰埅锛氬伐浣滃彴銆佷笓棰樼爺绌躲€佷釜浜鸿褰曘€佷釜浜虹煡璇嗗簱銆丅log銆丳odcast銆佸懆鏈熸€荤粨銆佹棩甯镐换鍔°€佷娇鐢ㄥ弽棣堛€佺郴缁熻缃€?
- 浠庡伐浣滃彴鏄剧ず鐪熷疄妯″潡鐘舵€侊細鍙敤銆佸凡鍋滄銆佷笉鍙敤銆佸け璐ワ紱涓嶄細鎶婃湭瀹屾垚妯″潡浼涓哄彲鐢ㄣ€?
- 鎵撳紑 Memos锛汳emos 鏄釜浜虹瑪璁扮殑鏃ュ父鍒涘缓銆佺紪杈戜笌淇濆瓨鐣岄潰銆?
- 鎸夐渶鍚姩骞舵墦寮€ Personal Notes銆丷esearch銆丅log銆丳odcast 鐨勭幇鏈夋湰鍦?Web UI锛涘仠姝㈡搷浣滀粎閽堝 PAW Desktop 鑷繁鍚姩骞惰褰曠殑杩涚▼銆?
- 姣忎釜妯″潡鐨勫惎鍔ㄦ搷浣滀覆琛屽寲锛涘苟鍙戠偣鍑汇€侀噸澶嶆墦寮€鎴栧苟鍙?Research 璇锋眰涓嶄細閲嶅鍒涘缓瀛愯繘绋嬨€傝嫢妯″潡绔彛鐢遍潪 PAW 杩涚▼鍗犵敤锛孭AW 浼氬畨鍏ㄥけ璐ワ紝缁濅笉鎸夌鍙ｅ仠姝㈣杩涚▼銆?
- Desktop 鍚姩鍓嶆娴嬫棦鏈夊仴搴?PAW Hub锛屽苟鐢?Windows named mutex 閬垮厤閲嶅鍙屽嚮蹇嵎鏂瑰紡瀵艰嚧 `7870` 閲嶅缁戝畾銆?
- 宸ヤ綔鍙颁笉鍐嶉殣寮忚姹傛垨鍚姩 Research锛涗粎杩涘叆鈥滀笓棰樼爺绌垛€濋〉闈㈡垨鎵ц鍒涘缓/瀵煎叆鎿嶄綔鏃舵墠杩炴帴/鍚姩 Research銆?
- 妯″潡鍚姩閿欒杩斿洖妯″潡鍚嶇О銆佸彲閲嶈瘯鐘舵€佸拰鍚姩鏃ュ織璺緞鐨勪腑鏂囪瘖鏂紱涓嶅寘鍚?owner token 鎴?grant銆?
- 鍚屾 Personal Notes 鐨勮祫浜?*鍏冩暟鎹?*鍒?Shared Integration Core锛涗笉鑷姩璇诲彇姝ｆ枃銆?
- 閫氳繃鏃㈡湁 Personal Notes authority 鍒涘缓/鎾ら攢鍗曡祫浜?Research grant锛汥esktop 涓嶇鍙戜篃涓嶄繚瀛?capability銆?
- 閫氳繃鏃㈡湁 Research API 浣跨敤 `asset_id + grant_id` 瀵煎叆宸叉槑纭巿鏉冪殑涓汉璁板綍锛涘唴瀹?SHA-256 涓庢函婧愮敱鏃㈡湁瀹夊叏濂戠害楠岃瘉銆?
- 鏌ョ湅 Research topic / 宸叉巿鏉冧釜浜鸿褰曡瘉鎹垪琛紱鎵撳紑鍘熸ā鍧楃晫闈㈡煡鐪嬪畬鏁存姤鍛婁笌鍘熷璇佹嵁銆?
- Feedback Inbox锛欱ug銆佹槗鐢ㄦ€с€佹柊闇€姹傘€丄I 杈撳嚭璐ㄩ噺銆佹€ц兘闂锛涙敮鎸?Markdown/JSON 瀵煎嚭銆?
- Desktop SQLite 澶囦唤鍏ュ彛銆?

## 褰撳墠涓嶅彲鐢ㄦ垨閮ㄥ垎鍙敤

- Personal Knowledge Studio锛氭湭鑷姩鍚姩銆傚叾鍘嗗彶绔彛涓?Personal Notes 鍐茬獊锛屼笖鎾ら攢鍚庣殑 RAG 璁块棶娌荤悊鏈畬鎴愶紱Alpha 鏄惧紡绂佺敤璇ヨ矾寰勩€?
- 鏃ュ父浠诲姟锛氬皻鏃犲疄闄呮ā鍧楋紝鐣岄潰鏄庣‘鏄剧ず鏈疄鐜般€?
- 楂樼骇 AI銆丼upervisor Agent銆佽嚜鍔ㄥ寲 RAG銆佽嚜鍔ㄥ寲缁存姢锛氭湭浣滀负 Alpha 鍙戝竷鏉′欢銆?
- Podcast 鐨勫疄闄呭綍闊?AI Provider 鍙敤鎬т緷璧栧叾鐙珛鏈湴閰嶇疆锛汥esktop 鍙姤鍛婂拰鎵撳紑鐪熷疄妯″潡锛屼笉浼€?Provider 鍙敤銆?

## Shared Integration Core 鐘舵€?

鏈€灏?Shared Integration Core 浣嶄簬 Desktop Hub 涓紝鍏峰锛氭ā鍧楁敞鍐?鍙戠幇銆佸仴搴疯仛鍚堛€佽祫浜у厓鏁版嵁鐧昏銆佽法妯″潡瀹¤銆佸弽棣堛€佺敓鍛藉懆鏈熻褰曘€丏esktop 澶囦唤鍜屽叡浜厤缃€?

鎺堟潈杩佺Щ鍘熷垯锛歚personal_notes` 鎺堟潈鍩熶粛浠?`modules\personal-notes\data\integration_authorization.sqlite3` 鐨勬棦鏈?ledger/API 涓哄敮涓€鏉冨▉鏉ユ簮銆侰ore 涓嶅垱寤虹浜屽 grant 璐︽湰锛屼笉浼氱鍙戝啿绐佹潈闄愩€?

## 瀹夊叏涓庢挙閿€璇箟

- 鐪熷疄 HTTP 瀹夊叏楠岃瘉宸插畬鎴愶細owner token銆佺煭鏃?expiry銆丅earer grant銆乹uery grant 鎷掔粷銆佸唴瀹?SHA-256銆佸璁°€佹挙閿€鍚庤法妯″潡鎷掔粷銆?
- grant銆乷wner token 涓嶅啓鍏?Desktop 鏁版嵁搴撱€佹闈㈠璁°€佽祫浜?metadata 鎴?URL銆?
- **鎾ら攢鏄湭鏉ヨ闂挙閿€锛屼笉鏄巻鍙插壇鏈垹闄ゃ€?* 宸茬粡鍦ㄦ巿鏉冩湁鏁堟湡鍐呭鍏?Research 鐨勫唴瀹逛細淇濈暀涓哄巻鍙茶瘉鎹紝閬垮厤闈欓粯鏀瑰啓鐮旂┒璁板綍銆?
- Alpha 涓嶄細鑷姩灏嗚繖浜涘巻鍙叉巿鏉冨壇鏈啓鍏?Knowledge/RAG銆佺紦瀛樸€佸鍑烘垨娲剧敓鎶ュ憡銆傝嫢灏嗘潵鍚敤 RAG/瀵煎嚭锛屽繀椤诲鍔犳樉寮忓綋鍓嶆巿鏉冩鏌ュ拰鐢ㄦ埛纭銆?
- 鐩稿悓姝ｆ枃浣嗘潵婧愯祫浜т笉鍚岋紝浼氫繚鐣欑嫭绔?Research document/provenance锛涘師濮嬪瓧鑺備粛鎸夊唴瀹?SHA-256 鍘婚噸澶嶇敤銆?

## 鐢ㄦ埛鏁版嵁銆佸浠戒笌鎭㈠

- Desktop 鏁版嵁锛歚E:\Productivity\PAW_Desktop_Data\paw_desktop.sqlite3`
- Desktop 澶囦唤锛歚E:\Productivity\PAW_Desktop_Data\backups\`
- 涓汉璁板綍涓?Memos锛歚modules\personal-notes\data\`锛堝惈 `memos`锛?
- Research 鏁版嵁锛歚modules\research\data\`
- 鍙戝竷鍓嶆仮澶嶅揩鐓э細`E:\Productivity\PAW_Recovery\pre_alpha_20261215_101405`
- 蹇収瀹屾暣鎬э細`SHA256_MANIFEST.json`锛涙仮澶嶈鏄庯細`RECOVERY.md`銆?

鎭㈠姝ラ锛氬厛鍋滄闇€瑕佹仮澶嶇殑 PAW API锛涘厛澶嶅埗褰撳墠鏁版嵁鐩綍浣滀负鏂扮殑淇濇姢鍓湰锛涘啀鎸?`RECOVERY.md` 灏嗙洰鏍囨ā鍧楃殑 snapshot data 鎷峰洖鍘熸暟鎹洰褰曪紱鏈€鍚庡惎鍔ㄥ苟妫€鏌?`/health`銆備笉瑕佽鐩?Memos銆丳ersonal Notes 鎴?Research 鏁版嵁鍓嶈烦杩囧綋鍓嶆暟鎹浠姐€?

## 瀹為檯楠屾敹缁撴灉

- Desktop Hub锛欻TTP health `ok`銆?
- 缁存姢鍥炲綊锛歚python -m compileall -q app tests` 閫氳繃锛沗pytest -q -ra` 涓?**13 passed**锛沗git diff --check` 閫氳繃銆?
- 涓枃鍥惧舰鐣岄潰锛氬凡楠岃瘉銆?
- 妗岄潰蹇嵎鏂瑰紡锛氬凡鍒涘缓銆?
- Personal Notes / Research锛氶€氳繃 Desktop 鎸夐渶鍚姩骞跺潎鍋ュ悍銆?
- Personal Notes 鍏冩暟鎹祫浜у悓姝ワ細宸查獙璇?1 鏉°€?
- 鍙嶉鎻愪氦/鎸佷箙鍖栵細宸查獙璇併€?
- Desktop 澶囦唤锛氬凡楠岃瘉鐢熸垚銆?
- 鐢熷懡鍛ㄦ湡鎭㈠/瀹夊叏鍋滄锛氬凡楠岃瘉 Hub 閲嶅惎鍚庤兘澶熷仠姝㈠叾宸茶褰曚笖鍛戒护琛屽尮閰嶇殑 Personal Notes/Research锛汳emos 5230 淇濇寔杩愯銆?
- Existing security contract锛氱湡瀹?HTTP 楠岃瘉缁撴灉宸蹭繚鐣欙紝涓旀柊澧炶法鏉ユ簮鍘婚噸鍥炲綊閫氳繃銆?

## 宸茬煡闂

瑙?`KNOWN_ISSUES.md`銆傚綋鏃舵鍦ㄨ繍琛岀殑 PAW Hub 鏄淮鎶ゅ墠鍚姩鐨?`0.1.0-alpha` 杩涚▼锛涜閫氳繃妗岄潰蹇嵎鏂瑰紡鐨勪笅涓€娆″惎鍔ㄥ姞杞芥湰缁存姢鐗堛€傚悗缁紑鍙戝皢浠?Feedback Inbox 鐨勭湡瀹炴棩甯镐娇鐢ㄥ弽棣堜负浼樺厛绾ц緭鍏ワ紝涓嶄細鏍规嵁鍗曟潯鍙嶉鑷姩淇敼鐢熶骇浠ｇ爜銆