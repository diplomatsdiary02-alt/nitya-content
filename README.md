# nitya-content

Nitya Media Agency ke posts, carousels aur videos, aur unhe approval ke baad post karne wala automation.

- `Post/`, `P-1` to `P-8/`: Instagram/Facebook images (public links for Buffer)
- `brand/brand-brain.md`: brand profile that every content task reads first
- `accounts/<naam>/schedule.csv`: har video ki ek line (status se pata chalta hai kahan tak pahuncha)
- `accounts/<naam>/videos/`: videos yahan daalein
- `scripts/`: Telegram approval desk + YouTube uploader
- `.github/workflows/queue.yml`: har 15 minute chalta hai
- `docs/SETUP-HINDI.md`: setup ke kadam (Hindi)
- `STOP` file ya Telegram `/stop`: sab upload ruk jaate hain

Chabiyan (tokens) kabhi is repo mein na likhein. Sirf GitHub Secrets mein.
