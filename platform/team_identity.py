"""Conservative competition-scoped identity resolution."""
import unicodedata
def norm(s):
    return " ".join(unicodedata.normalize("NFKC",s).casefold().split())
def unique(value,keys):
    matches={k for k in keys if norm(k)==norm(value)}
    if len(matches)!=1: raise ValueError("Unknown or ambiguous identity: "+value)
    return next(iter(matches))
EPL_ALIASES={"coventry city":"Coventry","ipswich town":"Ipswich","hull city":"Hull","leeds united":"Leeds","brighton and hove albion":"Brighton","newcastle united":"Newcastle","tottenham hotspur":"Tottenham"}
def resolve_team(value,keys,epl=False):
    matches={k for k in keys if norm(k)==norm(value)}
    if epl and norm(value) in EPL_ALIASES:
        matches.update(k for k in keys if norm(k)==norm(EPL_ALIASES[norm(value)]))
    if len(matches)!=1: raise ValueError("Unknown or ambiguous team: "+value)
    return next(iter(matches))
def resolve(d,f):
    league=unique(f["league"],d.league.unique())
    rows=d[d.league==league]
    keys=set(rows.home_key)|set(rows.away_key)
    epl=norm(league) in {"e0","england premier league","premier league","epl"}
    h=resolve_team(f["home"],keys,epl);a=resolve_team(f["away"],keys,epl)
    if h==a: raise ValueError("Same canonical team")
    return dict(league=league,home=h,away=a,kickoff=f["kickoff"])
