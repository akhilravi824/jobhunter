"""Explainable title/location shortlist. Not a resume or AI probability score."""
from datetime import date
import re

POSITIVE={"offered","conditional","transfer_only"}
STOP={"a","an","the","and","of","for","to","in","at"}

def words(text):
    return set(re.findall(r"[a-z0-9]+",str(text).lower()))-STOP

def rank_jobs(jobs, profile, today=None):
    today=today or date.today()
    roles=[words(x) for x in profile.get("target_roles",[]) if words(x)]
    locations=[str(x).strip().lower() for x in profile.get("preferred_locations",[]) if str(x).strip()]
    result=[]
    for j in jobs:
        if j.get("status")!="open" or j.get("employment_type")!="full_time" or not j.get("verified_at"):
            continue
        if profile.get("visa_required",True) and j.get("sponsorship_status") not in POSITIVE:
            continue
        title_words=words(j.get("title",""))
        overlap=max((len(r & title_words)/len(r) for r in roles),default=0)
        fit="strong" if overlap>=.75 else "adjacent" if overlap>=.4 else "stretch"
        matched=any(x in str(j.get("location","")).lower() for x in locations)
        try:
            posted=date.fromisoformat(j.get("posted_date") or "")
            if posted>today:posted=None
        except (ValueError,TypeError):
            posted=None
        result.append({"job":j,"fit":fit,"title_overlap":overlap,
                       "location_preference_match":matched,
                       "posted_date":posted.isoformat() if posted else None,
                       "recent":bool(posted and 0<=(today-posted).days<=6),
                       "transfer_only":j.get("sponsorship_status")=="transfer_only",
                       "method":"title terms only; resume skills not assessed"})
    tiers={"strong":0,"adjacent":1,"stretch":2}
    result.sort(key=lambda x:(tiers[x["fit"]],not x["recent"],
                              not x["location_preference_match"],
                              -date.fromisoformat(x["posted_date"]).toordinal() if x["posted_date"] else 0,
                              -x["title_overlap"],str(x["job"].get("id",""))))
    return result
