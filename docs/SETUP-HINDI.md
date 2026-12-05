# सेटअप गाइड (हिंदी): Telegram मंज़ूरी + YouTube अपलोड

यह एक बार का काम है। कंप्यूटर के ब्राउज़र में करें। चाबियाँ (token, secret) कभी चैट में न भेजें,
सिर्फ़ GitHub Secrets में डालें।

## यह कैसे चलता है
1. आप वीडियो `accounts/nitya-media-agency/videos/` में डालते हैं।
2. `schedule.csv` में उसकी एक लाइन जोड़ते हैं और `status` में **Draft** लिखते हैं।
3. हर 15 मिनट में सिस्टम चलता है और Telegram पर प्रीव्यू और तीन बटन भेजता है: **Approve / Changes / Reject**।
4. **Approve** दबाने के बाद ही वीडियो YouTube पर जाता है। कुछ न दबाएँ तो कुछ अपलोड नहीं होता।
5. वीडियो या कैप्शन बदल दिया तो मंज़ूरी रद्द हो जाती है और नया प्रीव्यू आता है।
6. नतीजा (लिंक या गड़बड़ी) CSV के `result` कॉलम और `logs/upload_log.csv` में लिखा जाता है, और Telegram पर भी आता है।
7. Telegram में **/stop** लिखें तो सारी अपलोडिंग रुक जाती है। **/resume** से फिर चालू।

## भाग 1: Telegram बॉट (5 मिनट)
1. Telegram में **@BotFather** खोलिए, `/newbot` भेजिए, नाम और यूज़रनेम चुनिए (जैसे `nitya_queue_bot`)।
2. BotFather एक **token** देगा। उसे संभालकर रखिए (अभी किसी को न भेजें)।
3. अपने नए बॉट को खोलकर **Start** दबाइए और एक संदेश (जैसे "hi") भेजिए।
4. अपनी **chat id** निकालिए: ब्राउज़र में खोलिए
   `https://api.telegram.org/bot<आपका-token>/getUpdates`
   (`<आपका-token>` की जगह असली token)। जवाब में `"chat":{"id":123456789` जैसा नंबर दिखेगा। वही chat id है।

## भाग 2: YouTube की अनुमति (Google Cloud, 30 से 40 मिनट)
1. console.cloud.google.com खोलिए (उसी Google अकाउंट से जो YouTube चैनल का मालिक है)।
2. ऊपर **Select a project → New project**, नाम `nitya-uploader`, **Create**।
3. **APIs & Services → Library** में **YouTube Data API v3** खोजकर **Enable** कीजिए।
4. **APIs & Services → OAuth consent screen**: User type **External**, ऐप का नाम और अपना ईमेल भरिए।
   **Scopes** में `.../auth/youtube.upload` जोड़िए। **Test users** में अपना ईमेल जोड़िए।
5. **ज़रूरी:** consent screen के पेज पर **Publish app** (Production) दबाइए। अगर ऐप "Testing"
   में रहा, तो Google की चाबी 7 दिन में ख़त्म हो जाती है और अपलोड बंद हो जाएँगे।
   (अपने ही चैनल के लिए "unverified app" की चेतावनी आएगी, वह ठीक है।)
6. **Credentials → Create credentials → OAuth client ID**, type **Desktop app**। बनने पर
   **Download JSON** दबाइए। फ़ाइल को `client_secret.json` नाम दीजिए।
7. अपने कंप्यूटर पर टर्मिनल खोलकर:
   ```
   pip install google-auth-oauthlib
   python get_youtube_token.py client_secret.json
   ```
   (`scripts/get_youtube_token.py` इसी रिपॉज़िटरी में है, पहले उसे डाउनलोड कर लीजिए।)
   ब्राउज़र खुलेगा, YouTube चैनल वाले Google अकाउंट से लॉगिन कीजिए। आख़िर में **REFRESH TOKEN** छपेगा।

## भाग 3: GitHub Secrets
रिपॉज़िटरी में **Settings → Secrets and variables → Actions → New repository secret**।
ये पाँच secrets बनाइए (नाम बिल्कुल ऐसे):

| नाम | क्या डालना है |
|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather वाला token |
| `TELEGRAM_CHAT_ID` | आपकी chat id |
| `NITYA_YT_CLIENT_ID` | `client_secret.json` के अंदर `client_id` |
| `NITYA_YT_CLIENT_SECRET` | `client_secret.json` के अंदर `client_secret` |
| `NITYA_YT_REFRESH_TOKEN` | भाग 2 के आख़िर वाला refresh token |

फिर **Actions** टैब में जाकर workflows चालू कर दीजिए (अगर GitHub पूछे), और **Nitya queue → Run workflow** से एक बार हाथ से चलाइए।

## भाग 4: पहला टेस्ट (ज़रूर private से)
`schedule.csv` में `V001` वाली Template लाइन की नक़ल बनाइए और:
- `file`: अपने वीडियो का पथ, जैसे `accounts/nitya-media-agency/videos/test1.mp4`
- `title`, `caption`: अपने शब्द
- `privacy`: **private** (पहले टेस्ट में यही रखें)
- `status`: **Draft**

Telegram पर प्रीव्यू आएगा। **Approve** दबाइए। अगले चक्र में वीडियो YouTube Studio में **Private** दिखेगा। देख लें कि सब ठीक है, फिर आगे `scheduled` या `public` चुनिए।

`privacy` के मतलब: `private` (सिर्फ़ आप), `scheduled` (YouTube तय तारीख़ और समय पर ख़ुद पब्लिश करे), `public` (तुरंत), `unlisted`।
`type` में **short** लिखेंगे तो शीर्षक में `#Shorts` अपने-आप जुड़ जाएगा। वीडियो खड़ा (vertical) और 3 मिनट से कम का होना चाहिए।
`ai_generated` में **true** लिखें अगर वीडियो में असली जैसा दिखने वाला AI वाला हिस्सा है।

## status के मतलब
Draft (भेजना है) → PendingApproval (आपके जवाब का इंतज़ार) → Approved → Uploaded।
दूसरे: Changes (आपने बदलाव माँगे), Rejected, Error (गड़बड़ी, `result` में कारण)।
Error पर सिस्टम अपने-आप दोबारा कोशिश नहीं करता, ताकि एक ही वीडियो दो बार न जाए।

## ध्यान रखने की बातें (ईमानदारी से)
- **YouTube की सीमाएँ:** Google की नीति के हिसाब से नए, बिना जाँच वाले API प्रोजेक्ट से अपलोड हुए वीडियो
  शुरू में **private** तक सीमित हो सकते हैं, जब तक Google अपनी "compliance audit" पूरी न कर दे।
  साथ ही रोज़ का कोटा सीमित होता है (एक अपलोड काफ़ी कोटा खाता है)। मैं Google का आधिकारिक पेज
  खोलकर इसकी पुष्टि नहीं कर पाया, इसलिए पहले टेस्ट में अपने वीडियो की स्थिति ज़रूर देखिए।
  अगर वीडियो private ही अटका रहे, तो YouTube API Services का audit फ़ॉर्म भरना पड़ेगा।
- **समय की देरी:** GitHub का 15 मिनट वाला चक्र कभी-कभी देर से चलता है। `scheduled` में असली
  पब्लिश का समय YouTube ख़ुद सँभालता है, तो उसमें देरी नहीं होती।
- **रिपॉज़िटरी में 60 दिन तक कोई गतिविधि न हो तो** GitHub अपने-आप चलने वाले workflows बंद कर देता है।
  Actions टैब से दोबारा चालू कर दीजिए।
- **YouTube कम्युनिटी पोस्ट** के लिए API नहीं है, वह Studio से हाथ से होगी।
- Instagram और Facebook अभी Buffer से चल रहे हैं। उन्हें इसी सिस्टम में जोड़ना अगला चरण है।
- नए अकाउंट के लिए: `accounts/` में नया फ़ोल्डर, उसकी `account.json` (नया `key`, जैसे `ABC`) और
  secrets `ABC_YT_CLIENT_ID`, `ABC_YT_CLIENT_SECRET`, `ABC_YT_REFRESH_TOKEN`।
