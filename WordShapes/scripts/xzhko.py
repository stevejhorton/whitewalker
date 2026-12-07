"""Do Chinese and Korean concepts have the same shapes as English?  (Steve: 'I assume so.')
Same method as xling3.py (shape = cosine to the translated noun/verb/adjective anchors, own anchor masked, no rotation, no training).
Models: spaCy zh_core_web_lg and ko_core_news_lg vectors (500k, trained on Chinese / Korean text). Translations are mine; words missing from a model are dropped.
Pre-registered: H1: P@1 far above chance in both. H2: lower than Spanish/French/German (0.63-0.73) because of different corpora, segmentation, and
 (Korean) word forms. H3: in each language, nouns match better than verbs/adjectives. Reported even if wrong."""
import numpy as np, collections, spacy
from spacy.vocab import Vocab
src = open('xling3.py').read().split("nlps = ")[0]; exec(src)
EN_A = [r[0] for r in (x.split() for x in A_.split('|'))]; EN_T = [r[0] for r in (x.split() for x in T_.split('|'))]
ZK = """water 水 물|fire 火 불|sun 太阳 태양|moon 月亮 달|tree 树 나무|house 房子 집|city 城市 도시|country 国家 나라|river 河 강|sea 海 바다|mountain 山 산|road 路 길|book 书 책|school 学校 학교|friend 朋友 친구|mother 母亲 어머니|father 父亲 아버지|child 孩子 아이|man 男人 남자|woman 女人 여자|king 国王 왕|queen 女王 여왕|dog 狗 개|cat 猫 고양이|horse 马 말|bird 鸟 새|fish 鱼 물고기|day 天 날|night 夜晚 밤|year 年 해|time 时间 시간|life 生活 삶|death 死亡 죽음|love 爱 사랑|war 战争 전쟁|peace 和平 평화|money 钱 돈|work 工作 일|game 游戏 게임|music 音乐 음악|word 词 단어|name 名字 이름|hand 手 손|head 头 머리|good 好 좋다|bad 坏 나쁘다|new 新 새롭다|old 老 오래되다|young 年轻 젊다|hot 热 뜨겁다|cold 冷 차갑다|long 长 길다|short 短 짧다|high 高 높다|low 低 낮다|fast 快 빠르다|slow 慢 느리다|happy 快乐 행복하다|sad 悲伤 슬프다|strong 强 강하다|weak 弱 약하다|rich 富 부유하다|poor 穷 가난하다|dark 黑暗 어둡다|true 真 참|free 自由 자유|empty 空 비다|full 满 가득|easy 容易 쉽다|beautiful 美丽 아름답다|clean 干净 깨끗하다|dirty 脏 더럽다|red 红 빨강|blue 蓝 파랑|green 绿 초록|white 白 흰색|black 黑 검정|eat 吃 먹다|drink 喝 마시다|sleep 睡觉 자다|run 跑 달리다|see 看 보다|hear 听 듣다|speak 说 말하다|think 想 생각하다|know 知道 알다|give 给 주다|take 拿 가지다|come 来 오다|go 去 가다|live 活 살다|die 死 죽다|kill 杀 죽이다|find 找 찾다|buy 买 사다|sell 卖 팔다|open 开 열다|close 关 닫다|win 赢 이기다|lose 输 지다|help 帮助 돕다|write 写 쓰다|read 读 읽다|learn 学习 배우다|teach 教 가르치다|build 建 짓다|break 打破 깨다|cut 切 자르다|hurt 受伤 다치다|pain 痛苦 고통|large 大 크다|small 小 작다|heavy 重 무겁다|sick 生病 아프다|fear 恐惧 두려움|anger 愤怒 분노|joy 喜悦 기쁨|truth 真相 진실|stone 石头 돌|wind 风 바람|rain 雨 비|snow 雪 눈|milk 牛奶 우유|bread 面包 빵|body 身体 몸|blood 血 피|voice 声音 목소리|door 门 문|window 窗户 창문|table 桌子 탁자|chair 椅子 의자|ship 船 배|bridge 桥 다리|garden 花园 정원|church 教堂 교회|doctor 医生 의사|teacher 老师 선생님|soldier 士兵 군인|student 学生 학생"""
def L2(x): return x / (np.linalg.norm(x) + 1e-12)
TR = {r.split()[0]: {'zh': r.split()[1], 'ko': r.split()[2]} for r in ZK.split('|')}
base = '/tmp/zh/'
V = {'zh': Vocab().from_disk(base + 'x/zh_core_web_lg/zh_core_web_lg-3.8.0/vocab'), 'ko': Vocab().from_disk(base + 'k/ko_core_news_lg/ko_core_news_lg-3.8.0/vocab')}
for l in V: print(l, 'vectors', V[l].vectors.shape)
mu = {l: V[l].vectors.data.mean(0) for l in V}
def fv(l, w):
    for c in ([w, w[:-1]] if (l == 'ko' and w.endswith('다')) else [w]):
        if V[l][c].has_vector: return V[l][c].vector.copy()
    return None
NOUNS = set(EN_A[:44]) | {'stone','wind','rain','snow','milk','bread','body','blood','voice','door','window','table','chair','ship','bridge','garden','church','doctor','teacher','soldier','student','fear','anger','joy','truth','pain'}
for lang in ('zh', 'ko'):
    items = []
    for kind, lst in (('A', EN_A), ('T', EN_T)):
        for w in lst:
            e = vec(G, gi, muG, PG, w); f = fv(lang, TR[w][lang])
            if e is None or f is None: continue
            items.append((w, TR[w][lang], kind, e, L2(f - mu[lang])))
    cnt = collections.Counter(tuple(np.round(x[4][:6], 5)) for x in items)
    drop = [x[1] for x in items if cnt[tuple(np.round(x[4][:6], 5))] > 1]; items = [x for x in items if x[1] not in drop]
    anc = [i for i, x in enumerate(items) if x[2] == 'A']; n = len(items)
    E = np.stack([x[3] for x in items]); Fm = np.stack([x[4] for x in items]); E = E / np.linalg.norm(E, axis=1)[:, None]
    SE = E @ E[anc].T; SF = Fm @ Fm[anc].T
    def corr(i, j):
        keep = [k for k, a in enumerate(anc) if a not in (i, j)]; a, b = SE[i, keep], SF[j, keep]; a = a - a.mean(); b = b - b.mean()
        return float(a @ b / np.linalg.norm(a) / np.linalg.norm(b))
    C = np.array([[corr(i, j) for j in range(n)] for i in range(n)]); rank = np.array([1 + np.sum(C[i] > C[i, i]) for i in range(n)])
    isn = np.array([x[0] in NOUNS for x in items])
    print(f'\n{lang}: pool {n} of {len(EN_A)+len(EN_T)} (missing/dropped {len(EN_A)+len(EN_T)-n}) | P@1 {np.mean(rank==1):.2f}  P@5 {np.mean(rank<=5):.2f}  P@10 {np.mean(rank<=10):.2f}  chance P@1 {1/n:.3f}')
    print(f'   nouns P@1 {np.mean(rank[isn]==1):.2f} (n={isn.sum()}) | verbs/adjectives P@1 {np.mean(rank[~isn]==1):.2f} (n={(~isn).sum()}) | mean corr right {np.mean(np.diag(C)):.2f} vs wrong {np.mean(C[~np.eye(n,dtype=bool)]):.2f}')
    print('   easiest:', [items[i][0] for i in np.argsort(rank)[:10]]); print('   hardest:', [items[i][0] for i in np.argsort(-rank)[:10]])
    for w in ('hurt','pain','large','small','thing'):
        t = {x[0]: i for i, x in enumerate(items)}
        if w in t: print(f'   {w}->{items[t[w]][1]}: rank {rank[t[w]]}, corr {C[t[w],t[w]]:.2f}')
