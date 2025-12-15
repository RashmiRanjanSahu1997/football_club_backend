from linkedin_api import Linkedin

email = "rashmiranjan.s@latitudetechnolabs.org"
password = "rashmi8249"

api = Linkedin(email, password)

profile = api.get_profile("rashmi-ranjan-sahu-738087227")

print("Full Name:", profile.get("firstName"), profile.get("lastName"))
print("Headline:", profile.get("headline"))
print("Experience:")
for exp in profile.get("experience", []):
    print("-", exp.get("title"), "|", exp.get("companyName"))
