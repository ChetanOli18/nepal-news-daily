import os
import secrets
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'news_portal.settings')
django.setup()

from django.contrib.auth.models import User
from accounts.models import AuthorProfile
from news.models import Category, Tag, Article, ArticleImage
from core.models import SiteSetting, BreakingNews
from media_gallery.models import PhotoGallery, GalleryImage, Video, MediaLibraryItem
from user_comments.models import Comment
from contact_us.models import ContactMessage, Subscriber
from django.utils import timezone
from datetime import timedelta
import urllib.request
from django.core.files.base import ContentFile

def download_placeholder_image(width=800, height=450, seed=1):
    """Download a placeholder image from picsum.photos"""
    try:
        url = f"https://picsum.photos/seed/{seed}/{width}/{height}"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        response = urllib.request.urlopen(req, timeout=10)
        return ContentFile(response.read(), name=f"placeholder_{seed}_{width}x{height}.jpg")
    except Exception as e:
        print(f"  [!] Could not download image (seed={seed}): {e}")
        return None

def create_seed_data():
    print("=" * 60)
    print("  SEEDING NEPAL NEWS DAILY PORTAL")
    print("  Comprehensive Demo Content")
    print("=" * 60)

    # ==========================================
    # 1. ADMIN & AUTHORS SETUP
    # ==========================================
    print("\n[1/10] Creating users and author profiles...")

    users_data = [
        {
            'username': 'admin',
            'email': 'admin@nepalnewsdaily.com',
            'first_name': 'Aarav',
            'last_name': 'Sharma',
            'is_staff': True,
            'is_superuser': True,
            'profile': {
                'name': 'Aarav Sharma',
                'bio': 'Senior Editor in Chief with 15+ years of experience covering Nepali politics, economic policy, and national developments. Previously worked with Kantipur Daily and Republica.',
                'email': 'aarav.sharma@nepalnewsdaily.com',
                'role': 'super_admin',
                'facebook_url': 'https://facebook.com/aaravsharma',
                'twitter_url': 'https://x.com/aaravsharma_np',
            }
        },
        {
            'username': 'editor_sita',
            'email': 'sita.adhikari@nepalnewsdaily.com',
            'first_name': 'Sita',
            'last_name': 'Adhikari',
            'is_staff': True,
            'is_superuser': False,
            'profile': {
                'name': 'Sita Adhikari',
                'bio': 'Lead Tech & Innovation journalist specializing in digital transformation and startup ecosystem in Nepal. MSc in Digital Media from Kathmandu University.',
                'email': 'sita.adhikari@nepalnewsdaily.com',
                'role': 'editor',
                'twitter_url': 'https://x.com/sita_tech',
            }
        },
        {
            'username': 'reporter_bikash',
            'email': 'bikash.kc@nepalnewsdaily.com',
            'first_name': 'Bikash',
            'last_name': 'KC',
            'is_staff': True,
            'is_superuser': False,
            'profile': {
                'name': 'Bikash KC',
                'bio': 'Sports correspondent covering cricket, football, and emerging Nepali athletes on international stages. Based in Kirtipur.',
                'email': 'bikash.kc@nepalnewsdaily.com',
                'role': 'author',
            }
        },
        {
            'username': 'reporter_anita',
            'email': 'anita.gurung@nepalnewsdaily.com',
            'first_name': 'Anita',
            'last_name': 'Gurung',
            'is_staff': True,
            'is_superuser': False,
            'profile': {
                'name': 'Anita Gurung',
                'bio': 'Health and Science reporter with a background in public health. Covers medical breakthroughs, wellness trends, and healthcare policy in Nepal.',
                'email': 'anita.gurung@nepalnewsdaily.com',
                'role': 'author',
            }
        },
    ]

    user_objects = {}
    for udata in users_data:
        profile_data = udata.pop('profile')
        user, created = User.objects.get_or_create(
            username=udata['username'],
            defaults={k: v for k, v in udata.items()}
        )
        if created:
            user.set_password(secrets.token_urlsafe(48))
            user.save()
            print(f"  Created user: {user.username} (set a password with manage.py changepassword)")
        profile, _ = AuthorProfile.objects.get_or_create(
            user=user,
            defaults=profile_data
        )
        user_objects[udata['username']] = user

    admin_user = user_objects['admin']
    editor_user = user_objects['editor_sita']
    sports_user = user_objects['reporter_bikash']
    health_user = user_objects['reporter_anita']

    # ==========================================
    # 2. SITE SETTINGS
    # ==========================================
    print("\n[2/10] Configuring site settings...")

    site = SiteSetting.get_settings()
    site.site_name = "Nepal News Daily"
    site.tagline = "Nepal's Premier Independent Digital News Portal"
    site.site_description = "Bringing you real-time breaking news, verified in-depth politics, financial markets, tech innovations, sports updates, and rich photo galleries across Nepal."
    site.contact_email = "contact@nepalnewsdaily.com"
    site.contact_phone = "+977 1 4248000 / +977 9851020304"
    site.contact_address = "Kathmandu Plaza, Kamaladi, Kathmandu, Nepal"
    site.facebook_url = "https://facebook.com/nepalnewsdaily"
    site.twitter_url = "https://x.com/nepalnewsdaily"
    site.instagram_url = "https://instagram.com/nepalnewsdaily"
    site.youtube_url = "https://youtube.com/@nepalnewsdaily"
    site.tiktok_url = "https://tiktok.com/@nepalnewsdaily"
    site.footer_copyright = "© 2026 Nepal News Daily. All rights reserved. Built with Django CMS."
    site.save()
    print("  Site settings configured.")

    # ==========================================
    # 3. CATEGORIES
    # ==========================================
    print("\n[3/10] Creating categories...")

    categories_data = [
        ("Politics", "National political developments, constitution news, parliament, elections", 1),
        ("Business", "Stock market, banking, hydropower, macroeconomics, trade, remittance", 2),
        ("Technology", "AI, IT start-ups, telecom, 5G, digital Nepal, software engineering", 3),
        ("Sports", "Cricket, football, martial arts, Olympics, Asian Games, CAN", 4),
        ("Entertainment", "Nepali film, music, theatre, OTT platforms, cultural festivals", 5),
        ("Health", "Public health, medical breakthroughs, wellness, hospitals, pandemic", 6),
        ("World", "Global headlines, regional diplomacy, international trade, UN, SAARC", 7),
        ("Lifestyle", "Travel, gastronomy, heritage sites, fashion, adventure tourism", 8),
        ("Education", "Universities, SEE/NEB, scholarships, academic research, EdTech", 9),
        ("Opinion", "Editorial columns, expert perspectives, thought leadership, analysis", 10),
    ]

    cats = {}
    for name, desc, order in categories_data:
        c, _ = Category.objects.get_or_create(
            name=name,
            defaults={'description': desc, 'order': order, 'is_active': True}
        )
        cats[name] = c
    print(f"  Created {len(cats)} categories.")

    # ==========================================
    # 4. TAGS
    # ==========================================
    print("\n[4/10] Creating tags...")

    tags_data = [
        "Nepal", "Kathmandu", "Economy", "Budget2026", "Elections", "Hydropower",
        "Cricket", "CAN", "AI-Tech", "Pokhara", "Tourism", "Infrastructure",
        "Education", "StartUp", "ClimateChange", "Lumbini", "Everest",
        "DigitalNepal", "Healthcare", "Parliament", "Diplomacy", "SouthAsia",
        "Football", "Olympics", "Film", "Music", "Agriculture", "Banking",
        "RealEstate", "Environment"
    ]
    tags = {}
    for t_name in tags_data:
        tg, _ = Tag.objects.get_or_create(name=t_name)
        tags[t_name] = tg
    print(f"  Created {len(tags)} tags.")

    # ==========================================
    # 5. ARTICLES (40+ articles)
    # ==========================================
    print("\n[5/10] Creating articles (this may take a moment for image downloads)...")

    sample_articles = [
        # ---- TECHNOLOGY ----
        {
            "title": "Government Unveils Landmark Digital Nepal Framework 2026 for High-Speed 5G Connectivity",
            "category": cats["Technology"],
            "author": editor_user,
            "is_featured": True,
            "is_breaking": True,
            "views_count": 8420,
            "short_description": "The Ministry of Communication and Information Technology has officially announced the Digital Nepal Framework 2026 targeting 100% fiber optic broadband access across all 77 districts.",
            "content": """<p><strong>Kathmandu:</strong> In a decisive step towards modernization, the Ministry of Communication and Information Technology today unveiled the <em>Digital Nepal Framework 2026</em>. The strategic initiative aims to establish high-speed 5G connectivity and fiber optic backbones across all 77 districts within the next 24 months.</p>
<p>Speaking at the press conference held in Singha Durbar, the Minister highlighted that digital governance, biometric national IDs, and automated revenue collection will form the pillars of this upgrade.</p>
<h3>Key Highlights of the Framework:</h3>
<ul>
<li><strong>Universal Broadband Access:</strong> Extending optical fiber to remote Himalayan local bodies.</li>
<li><strong>E-Governance Integration:</strong> Unified citizen portal for citizenship, passport, and taxation processing.</li>
<li><strong>IT Hub Incubators:</strong> Launching state-backed tech parks in Lalitpur, Pokhara, and Biratnagar.</li>
<li><strong>Cybersecurity Division:</strong> Establishing a national cybersecurity operations center under NTA supervision.</li>
</ul>
<p>Industry leaders and tech entrepreneurs have overwhelmingly welcomed the roadmap, citing enhanced opportunities for software export and remote engineering talent in Nepal.</p>
<p>The framework also allocates NPR 15 billion for rural digital literacy programs, ensuring no community is left behind in the digital transformation journey.</p>""",
            "tags": [tags["Nepal"], tags["AI-Tech"], tags["Infrastructure"], tags["DigitalNepal"]],
            "status": "published",
            "img_seed": 101
        },
        {
            "title": "Kathmandu Hosts South Asia's Largest AI and Machine Learning Summit 2026",
            "category": cats["Technology"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 3150,
            "short_description": "Over 2,000 tech professionals, researchers, and entrepreneurs gathered at the Hyatt Regency for the inaugural SAARC AI Summit.",
            "content": """<p><strong>Kathmandu:</strong> The capital hosted the first-ever South Asian AI & Machine Learning Summit, attracting delegates from eight SAARC nations and keynote speakers from Google DeepMind, Microsoft Research Asia, and IIT Delhi.</p>
<p>The two-day event featured live demonstrations of locally-developed AI models for Nepali language processing, agricultural yield prediction, and disaster response automation.</p>
<p>Nepal's growing community of AI researchers presented papers on glacial lake monitoring using satellite imagery and deep learning, drawing significant interest from international development agencies.</p>""",
            "tags": [tags["Nepal"], tags["AI-Tech"], tags["Kathmandu"]],
            "status": "published",
            "img_seed": 102
        },
        {
            "title": "Nepal Telecom Launches Nationwide 5G Network in Major Urban Centers",
            "category": cats["Technology"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 2780,
            "short_description": "High-speed 5G services now available in Kathmandu, Pokhara, Biratnagar, and Bharatpur with speeds exceeding 1 Gbps.",
            "content": """<p><strong>Kathmandu:</strong> Nepal Telecom officially launched its 5G network services across four major cities, marking a historic milestone in the country's telecommunications journey.</p>
<p>The launch ceremony, attended by the Prime Minister and telecom industry leaders, demonstrated real-time 4K video streaming, IoT device connectivity, and remote surgical consultation capabilities.</p>
<p>Subscribers can access 5G plans starting at NPR 999 per month, with enterprise packages designed for hospitals, universities, and manufacturing facilities.</p>""",
            "tags": [tags["Nepal"], tags["DigitalNepal"], tags["Infrastructure"]],
            "status": "published",
            "img_seed": 103
        },

        # ---- BUSINESS ----
        {
            "title": "Nepal Hydro Power Sector Attracts $1.2 Billion Foreign Direct Investment Commitment",
            "category": cats["Business"],
            "author": admin_user,
            "is_featured": True,
            "is_breaking": False,
            "views_count": 6890,
            "short_description": "Major international clean energy consortiums sign tripartite MOUs to construct 1,200 MW run-of-the-river hydroelectric power facilities in Karnali Basin.",
            "content": """<p><strong>Kathmandu:</strong> Nepal's clean energy ambitions received a significant boost as foreign investors committed $1.2 billion for major hydroelectric projects in the Karnali hydro basin.</p>
<p>The Investment Board Nepal (IBN) confirmed that the project agreements include power trade protocols aimed at exporting surplus electricity to neighboring Bangladesh and India during the wet season.</p>
<p>Analysts note that this inflow will strengthen Nepal's foreign exchange reserves while creating over 12,000 engineering and construction jobs locally over the next five years.</p>
<p>The agreement also includes technology transfer clauses ensuring Nepali engineers receive hands-on training in advanced turbine design and dam safety monitoring systems.</p>""",
            "tags": [tags["Nepal"], tags["Economy"], tags["Hydropower"]],
            "status": "published",
            "img_seed": 201
        },
        {
            "title": "Nepal Rastra Bank Reports Record Remittance Inflow of NPR 140 Billion in Single Month",
            "category": cats["Business"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": True,
            "views_count": 5450,
            "short_description": "Official central bank statistics reveal formal banking channel remittances surged by 18.5% year-on-year, driving foreign currency reserves to historic highs.",
            "content": """<p><strong>Kathmandu:</strong> Foreign exchange reserves reached an all-time high of NPR 2.1 Trillion as formal banking remittance channels recorded unprecedented monthly inflows.</p>
<p>Central bank officials attributed the growth to expanded digital remittance apps and reduced transaction commission fees.</p>
<p>The Governor stated that mobile wallet integrations with Gulf country banking systems have made formal transfers faster and cheaper than informal hawala channels.</p>""",
            "tags": [tags["Nepal"], tags["Economy"], tags["Budget2026"], tags["Banking"]],
            "status": "published",
            "img_seed": 202
        },
        {
            "title": "Pokhara International Airport Sees 45% Surge in Tourist Charter Flights",
            "category": cats["Business"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 3920,
            "short_description": "Direct flight routes from East Asian capital cities boost hotel occupancy rates across Pokhara and Mustang travel circuits.",
            "content": """<p><strong>Pokhara:</strong> Pokhara International Airport has recorded its busiest aviation month to date, receiving charter flights carrying mountain trekkers and pilgrimage groups from Seoul, Tokyo, and Kuala Lumpur.</p>
<p>Hotel occupancy in Lakeside crossed 85% for the first time since the airport's international launch, with adventure tourism operators reporting fully booked paragliding and ultra-light aircraft experiences through December.</p>""",
            "tags": [tags["Pokhara"], tags["Tourism"], tags["Economy"]],
            "status": "published",
            "img_seed": 203
        },
        {
            "title": "NEPSE Index Crosses 3,000 Points Milestone as Banking Stocks Rally",
            "category": cats["Business"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 4230,
            "short_description": "Nepal Stock Exchange reaches historic high driven by banking, hydropower, and microfinance sector gains amid improved economic indicators.",
            "content": """<p><strong>Kathmandu:</strong> The Nepal Stock Exchange (NEPSE) index breached the 3,000 points mark for the first time, fueled by strong quarterly earnings from commercial banks and hydropower companies.</p>
<p>Market analysts attributed the rally to declining inflation, stable interest rates, and growing retail investor participation through mobile trading platforms.</p>
<p>Trading volumes exceeded NPR 8 billion in a single session, with NIC Asia Bank and Nabil Bank leading the gainers list.</p>""",
            "tags": [tags["Nepal"], tags["Economy"], tags["Banking"]],
            "status": "published",
            "img_seed": 204
        },

        # ---- SPORTS ----
        {
            "title": "Nepal National Cricket Team Triumphs Over UAE in Thrilling T20 Series Final",
            "category": cats["Sports"],
            "author": sports_user,
            "is_featured": True,
            "is_breaking": True,
            "views_count": 12120,
            "short_description": "A stellar all-round performance by skipper Dipendra Singh Airee leads Nepal to a historic 5-wicket victory at the Tribhuvan University Cricket Ground in Kirtipur.",
            "content": """<p><strong>Kirtipur:</strong> Tens of thousands of passionate fans cheered at the TU Cricket Ground as Nepal secured a thrilling 5-wicket victory over the United Arab Emirates in the final match of the International T20 Cup.</p>
<p>Chasing a target of 172 runs, Nepal reached the goal with three balls to spare, driven by a sensational unbeaten 68 off 34 deliveries by captain Dipendra Singh Airee. The atmosphere was electric as celebratory cheers reverberated across Kathmandu Valley.</p>
<h3>Match Scorecard Highlights:</h3>
<ul>
<li>UAE: 171/7 in 20 overs</li>
<li>Nepal: 175/5 in 19.3 overs</li>
<li>Player of the Match: Dipendra Singh Airee (68* off 34 balls, 2/28)</li>
</ul>
<p>CAN President praised the team's fighting spirit and announced a cash prize of NPR 5 million for the squad.</p>""",
            "tags": [tags["Nepal"], tags["Cricket"], tags["CAN"]],
            "status": "published",
            "img_seed": 301
        },
        {
            "title": "Nepal U-23 Football Squad Advances to Asian Games Semi-Final for First Time",
            "category": cats["Sports"],
            "author": sports_user,
            "is_featured": True,
            "is_breaking": False,
            "views_count": 7850,
            "short_description": "A historic 2-1 victory over Thailand propels Nepal into the semi-finals, sparking nationwide celebrations.",
            "content": """<p><strong>Nagoya:</strong> Nepal's U-23 football team scripted history by defeating Thailand 2-1 in the Asian Games quarter-final, advancing to the semi-finals for the first time ever.</p>
<p>Goals from Bimal Gharti Magar (23') and Manish Dangi (78') sealed a memorable victory, with goalkeeper Kiran Limbu producing world-class saves to preserve the lead.</p>
<p>Thousands gathered at Dasarath Stadium in Kathmandu to watch the match on giant screens, erupting in jubilation at the final whistle. The All Nepal Football Association (ANFA) declared a bonus of NPR 2 million for each player.</p>""",
            "tags": [tags["Nepal"], tags["Football"]],
            "status": "published",
            "img_seed": 302
        },
        {
            "title": "Nepali Para-Athlete Wins Gold Medal at World Para Athletics Championships",
            "category": cats["Sports"],
            "author": sports_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 3450,
            "short_description": "Inspiring performance in the 100m T47 category earns Nepal its first-ever gold at the global para-athletics event.",
            "content": """<p><strong>Kobe, Japan:</strong> Nepal celebrated a landmark achievement as para-athlete Ram Krishna Mahato won gold in the 100m T47 sprint at the World Para Athletics Championships.</p>
<p>Clocking 11.42 seconds, Mahato beat competitors from 15 nations. The victory is Nepal's first gold medal at any World Para Athletics event.</p>""",
            "tags": [tags["Nepal"], tags["Olympics"]],
            "status": "published",
            "img_seed": 303
        },
        {
            "title": "Nepal Premier League Cricket Set to Feature International Stars from IPL and BBL",
            "category": cats["Sports"],
            "author": sports_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 4200,
            "short_description": "The upcoming NPL season attracts top international cricketers, boosting Nepal's domestic cricket ecosystem.",
            "content": """<p><strong>Kathmandu:</strong> The Nepal Premier League (NPL) announced that 12 international cricketers from IPL, BBL, and CPL franchises will participate in the upcoming season.</p>
<p>The six-team tournament, scheduled to be held at the TU Cricket Ground in Kirtipur, will feature live broadcasting across South Asia, marking a significant step in commercializing Nepali cricket.</p>""",
            "tags": [tags["Nepal"], tags["Cricket"], tags["CAN"]],
            "status": "published",
            "img_seed": 304
        },

        # ---- POLITICS ----
        {
            "title": "Parliamentary Committee Approves Reform Bill to Accelerate Infrastructure Projects",
            "category": cats["Politics"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 3430,
            "short_description": "The House of Representatives Committee on Development passes landmark land acquisition reforms aimed at eliminating national highway construction bottlenecks.",
            "content": """<p><strong>Kathmandu:</strong> A long-pending amendment bill intended to streamline land acquisition and environmental clearance for national pride projects cleared its final committee review in Parliament today.</p>
<p>The new legislative clause sets strict 90-day timelines for compensation disbursement and forest clearance approval, tackling delays that previously stalled fast-track expressways and tunnel projects.</p>
<p>Opposition lawmakers demanded additional safeguards for indigenous land rights, while the ruling coalition assured that community consent protocols will remain intact.</p>""",
            "tags": [tags["Nepal"], tags["Parliament"], tags["Infrastructure"]],
            "status": "published",
            "img_seed": 401
        },
        {
            "title": "Nepal and India Sign Historic Cross-Border Railway Agreement in New Delhi",
            "category": cats["Politics"],
            "author": admin_user,
            "is_featured": True,
            "is_breaking": True,
            "views_count": 7650,
            "short_description": "A bilateral agreement paves the way for railway connectivity from Kathmandu to Raxaul, transforming regional trade logistics.",
            "content": """<p><strong>New Delhi:</strong> The Prime Ministers of Nepal and India today signed a landmark bilateral agreement for the construction of a cross-border railway line connecting Kathmandu to the Indian border town of Raxaul.</p>
<p>The 145-kilometer rail corridor, estimated at $3.2 billion, will feature electric broad-gauge tracks capable of carrying both passengers and freight. India will provide concessional financing through its Line of Credit facility.</p>
<p>Trade experts predict the railway will reduce cargo transit time from 12 hours to 3 hours, dramatically cutting logistics costs for Nepali exporters.</p>""",
            "tags": [tags["Nepal"], tags["Diplomacy"], tags["Infrastructure"], tags["SouthAsia"]],
            "status": "published",
            "img_seed": 402
        },
        {
            "title": "Local Elections 2026: Election Commission Finalizes Voter Registry with 18.7 Million Eligible Voters",
            "category": cats["Politics"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 4120,
            "short_description": "The Election Commission of Nepal confirms the updated voter list ahead of the upcoming municipal and ward-level elections.",
            "content": """<p><strong>Kathmandu:</strong> The Election Commission today released the final voter registry, confirming 18.7 million eligible voters for the upcoming local elections.</p>
<p>New voter registrations saw a 12% increase among 18-25 year olds, attributed to online registration drives and social media awareness campaigns.</p>
<p>The Commission also announced the deployment of electronic voting machines (EVMs) in 15 pilot districts for the first time.</p>""",
            "tags": [tags["Nepal"], tags["Elections"], tags["Parliament"]],
            "status": "published",
            "img_seed": 403
        },
        {
            "title": "Nepal Army Engineers Complete Multi-Span Motorable Bridge over Sun Kosi River",
            "category": cats["Politics"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 2290,
            "short_description": "The newly completed 320-meter bridge connects remote eastern district headquarters directly to the Mid-Hill Highway.",
            "content": """<p><strong>Sindhuli:</strong> Transport connectivity between eastern hill districts and Kathmandu took a giant leap forward with the formal inauguration of the Sun Kosi bridge built by Army engineering corps ahead of deadline.</p>
<p>The steel truss bridge, designed to withstand extreme monsoon flooding, will serve an estimated 50,000 residents who previously relied on seasonal ferry crossings.</p>""",
            "tags": [tags["Nepal"], tags["Infrastructure"]],
            "status": "published",
            "img_seed": 404
        },

        # ---- ENTERTAINMENT ----
        {
            "title": "Kathmandu Valley Heritage Restoration Project Reaches 90% Completion Benchmark",
            "category": cats["Entertainment"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 3780,
            "short_description": "Traditional Newari artisans and archaeological experts complete the painstaking reconstruction of historic temples in Patan and Bhaktapur Durbar Squares.",
            "content": """<p><strong>Lalitpur:</strong> Master woodcarvers and stone sculptors were recognized today as the Department of Archaeology marked 90% completion of earthquake heritage restoration across Kathmandu Valley.</p>
<p>The restored monuments utilize authentic lime-surkhi mortar and traditional wooden joinery, ensuring historical authenticity alongside seismic resilience.</p>
<p>UNESCO representatives lauded Nepal's commitment to preserving World Heritage Sites and announced additional technical support for the remaining reconstruction work.</p>""",
            "tags": [tags["Nepal"], tags["Kathmandu"], tags["Tourism"]],
            "status": "published",
            "img_seed": 501
        },
        {
            "title": "Nepali Film 'Pahad Ko Geet' Wins Best Foreign Language Film at Venice Film Festival",
            "category": cats["Entertainment"],
            "author": editor_user,
            "is_featured": True,
            "is_breaking": True,
            "views_count": 9200,
            "short_description": "Director Deepak Rauniyar's latest masterpiece receives standing ovation and prestigious Golden Lion nomination at the 83rd Venice International Film Festival.",
            "content": """<p><strong>Venice:</strong> Nepali cinema achieved its greatest international recognition as 'Pahad Ko Geet' (Song of the Mountains) won the Best Foreign Language Film award at the 83rd Venice International Film Festival.</p>
<p>The film tells the story of a young Sherpa woman navigating modernity while preserving her ancestral traditions in the shadow of Everest. Shot entirely in the Solukhumbu region, it features an all-Nepali cast and crew.</p>
<p>Director Deepak Rauniyar dedicated the award to 'every Nepali storyteller who dares to dream beyond borders.'</p>""",
            "tags": [tags["Nepal"], tags["Film"], tags["Everest"]],
            "status": "published",
            "img_seed": 502
        },
        {
            "title": "Dashain Festival 2026: Airlines Add 150 Extra Domestic Flights to Meet Travel Demand",
            "category": cats["Entertainment"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 4560,
            "short_description": "Record pre-booking numbers prompt airlines to deploy additional aircraft on Kathmandu-Biratnagar, Kathmandu-Nepalgunj routes.",
            "content": """<p><strong>Kathmandu:</strong> With Dashain approaching, Nepal's domestic airlines have collectively added 150 extra flights to accommodate the massive surge in homeward-bound travelers.</p>
<p>Buddha Air, Yeti Airlines, and Shree Airlines reported that all regular flights are sold out through the festival period, prompting the Civil Aviation Authority to approve extended operating hours at Tribhuvan International Airport.</p>""",
            "tags": [tags["Nepal"], tags["Tourism"]],
            "status": "published",
            "img_seed": 503
        },
        {
            "title": "Nepali Band 'The Elements' Announces World Tour Spanning 15 Countries",
            "category": cats["Entertainment"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 2890,
            "short_description": "Nepal's most popular rock band will perform in the USA, UK, Australia, Japan, and multiple Gulf nations starting January 2027.",
            "content": """<p><strong>Kathmandu:</strong> The Elements, one of Nepal's most iconic rock bands, announced their first-ever world tour covering 15 countries across four continents.</p>
<p>The 'Himalayan Echoes World Tour' will kick off in New York in January 2027 and conclude in Sydney in April, with stops in London, Dubai, Tokyo, and Doha.</p>""",
            "tags": [tags["Nepal"], tags["Music"]],
            "status": "published",
            "img_seed": 504
        },

        # ---- HEALTH ----
        {
            "title": "Ministry of Health Launches Free Public Telemedicine Service for Remote Himalayan Regions",
            "category": cats["Health"],
            "author": health_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 3120,
            "short_description": "Villages in Karnali and Mustang regions gain 24/7 direct video consultations with specialist doctors at Bir Hospital and T.U. Teaching Hospital.",
            "content": """<p><strong>Kathmandu:</strong> Patients living in high-altitude mountain districts can now consult top medical specialists in Kathmandu via satellite tele-clinics launched by the Department of Health Services.</p>
<p>The program includes diagnostic digital stethoscopes, ECG transmitters, and electronic prescription delivery directly to health post workers.</p>
<p>Over 500 successful remote consultations have already been conducted in the pilot phase, significantly reducing the need for costly emergency helicopter evacuations.</p>""",
            "tags": [tags["Nepal"], tags["Healthcare"], tags["Infrastructure"]],
            "status": "published",
            "img_seed": 601
        },
        {
            "title": "Kathmandu Valley Air Quality Index Improves Significantly After Monsoon Rains",
            "category": cats["Health"],
            "author": health_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 2870,
            "short_description": "Fresh mountain breezes and seasonal rain clear particulate dust across Lalitpur, Bhaktapur, and Kathmandu metropolitan areas.",
            "content": """<p><strong>Kathmandu:</strong> Residents across the Valley experienced crystal clear blue skies today as rain cleared winter dust emissions, bringing AQI levels to optimal green indicators.</p>
<p>The Department of Environment confirmed that PM2.5 levels dropped below 30 µg/m³ across all monitoring stations, the lowest reading in over three years.</p>
<p>Health officials urged residents to take advantage of the clean air window for outdoor activities while reinforcing plans for permanent emission reduction measures.</p>""",
            "tags": [tags["Kathmandu"], tags["Nepal"], tags["Environment"]],
            "status": "published",
            "img_seed": 602
        },
        {
            "title": "Nepal's First Robotic Surgery Center Opens at Grande International Hospital",
            "category": cats["Health"],
            "author": health_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 4150,
            "short_description": "State-of-the-art da Vinci surgical robot enables minimally invasive cardiac and urological procedures in Kathmandu for the first time.",
            "content": """<p><strong>Kathmandu:</strong> Grande International Hospital inaugurated Nepal's first robotic surgery center, equipped with the latest da Vinci Xi surgical system.</p>
<p>The center will perform complex cardiac, urological, and gynecological surgeries with enhanced precision and faster patient recovery times.</p>
<p>Hospital officials stated that over 20 Nepali surgeons have completed international robotic surgery training programs in preparation for the launch.</p>""",
            "tags": [tags["Nepal"], tags["Healthcare"], tags["AI-Tech"]],
            "status": "published",
            "img_seed": 603
        },

        # ---- WORLD ----
        {
            "title": "Global Stock Markets Rally as Central Banks Signal Interest Rate Moderation",
            "category": cats["World"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 2940,
            "short_description": "Equity markets in Tokyo, London, and New York posted solid gains following indications of stable economic growth and easing inflation.",
            "content": """<p><strong>New York:</strong> Global financial markets reacted positively to central bank economic forecasts, pushing major market indices to near multi-month highs.</p>
<p>Economists predict stable commodity prices and sustained trade flows will bolster developing economy growth rates through the second half of the year.</p>
<p>The S&P 500 gained 2.3%, while the Nikkei 225 and FTSE 100 posted gains of 1.8% and 1.5% respectively.</p>""",
            "tags": [tags["Economy"], tags["Diplomacy"]],
            "status": "published",
            "img_seed": 701
        },
        {
            "title": "SAARC Foreign Ministers Meeting in Colombo Agrees on Regional Climate Action Pact",
            "category": cats["World"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 1840,
            "short_description": "Eight South Asian nations commit to joint carbon emission targets and shared disaster response protocols for the Himalayan watershed.",
            "content": """<p><strong>Colombo:</strong> SAARC foreign ministers concluded a three-day summit by signing the Regional Climate Action Pact, committing member nations to reduce carbon emissions by 30% by 2035.</p>
<p>Nepal's delegation successfully advocated for special provisions recognizing mountain nations' vulnerability to glacial lake outburst floods (GLOFs) and securing dedicated climate adaptation funding.</p>""",
            "tags": [tags["Nepal"], tags["SouthAsia"], tags["ClimateChange"], tags["Diplomacy"]],
            "status": "published",
            "img_seed": 702
        },
        {
            "title": "UN General Assembly Adopts Resolution on Digital Rights Sponsored by Nepal",
            "category": cats["World"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 1560,
            "short_description": "Nepal-led resolution on internet access as a fundamental human right receives overwhelming support from 156 member states.",
            "content": """<p><strong>New York:</strong> The United Nations General Assembly adopted a landmark resolution, co-sponsored by Nepal and 42 other nations, declaring universal internet access as a fundamental human right.</p>
<p>Nepal's Permanent Representative praised the achievement as a victory for developing nations striving to bridge the digital divide.</p>""",
            "tags": [tags["Nepal"], tags["Diplomacy"], tags["DigitalNepal"]],
            "status": "published",
            "img_seed": 703
        },

        # ---- LIFESTYLE ----
        {
            "title": "Annapurna Circuit Voted Top Cultural Trekking Destination in Asia for 2026",
            "category": cats["Lifestyle"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 5150,
            "short_description": "Leading global travel magazine rankings praise Nepal's hospitable teahouse culture, spectacular Himalayan vistas, and improved sustainable eco-trails.",
            "content": """<p><strong>Pokhara:</strong> The Annapurna Circuit has once again been crowned Asia's premier trekking route by Lonely Planet and National Geographic Traveler.</p>
<p>Enhanced safety shelters, solar-powered communication stations, and community-managed waste recycling stations were cited as key improvements that elevated trekker satisfaction scores in 2026.</p>
<p>The annual trekker count exceeded 65,000 this season, with visitors from the UK, Germany, and Japan leading international arrivals.</p>""",
            "tags": [tags["Nepal"], tags["Pokhara"], tags["Tourism"], tags["Everest"]],
            "status": "published",
            "img_seed": 801
        },
        {
            "title": "Kathmandu's Street Food Scene Gets International Recognition from CNN Travel",
            "category": cats["Lifestyle"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 3680,
            "short_description": "CNN Travel features Kathmandu among top 10 street food cities in Asia, highlighting momos, chatamari, and sel roti.",
            "content": """<p><strong>Kathmandu:</strong> CNN Travel has ranked Kathmandu among Asia's top 10 street food destinations, praising the city's diverse culinary heritage.</p>
<p>The feature highlighted iconic Nepali street foods including steamed buff momos from Newari joints in Ason, crispy chatamari from Patan, and sweet sel roti from festival carts.</p>
<p>Local food tour operators reported a 40% increase in bookings following the international coverage.</p>""",
            "tags": [tags["Nepal"], tags["Kathmandu"], tags["Tourism"]],
            "status": "published",
            "img_seed": 802
        },
        {
            "title": "Lumbini Peace Garden Expansion Project Inaugurated with International Buddhist Conference",
            "category": cats["Lifestyle"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 2340,
            "short_description": "The expanded sacred garden now features meditation centers, research libraries, and eco-lodges for pilgrims from across the world.",
            "content": """<p><strong>Lumbini:</strong> The Lumbini Development Trust inaugurated the expanded Peace Garden complex alongside a three-day International Buddhist Conference attended by monks and scholars from 25 countries.</p>
<p>The new facilities include a digital museum showcasing the life of Lord Buddha through interactive AR experiences, a research library with rare palm-leaf manuscripts, and sustainable bamboo eco-lodges.</p>""",
            "tags": [tags["Nepal"], tags["Lumbini"], tags["Tourism"]],
            "status": "published",
            "img_seed": 803
        },

        # ---- EDUCATION ----
        {
            "title": "Tribhuvan University Announces Comprehensive Syllabus Modernization and Research Grants",
            "category": cats["Education"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 3650,
            "short_description": "TU introduces semester-system credit transfers, mandatory AI ethics courses, and NPR 500 Million in competitive research grants.",
            "content": """<p><strong>Kirtipur:</strong> Nepal's largest university today unveiled a major academic restructuring package designed to align higher education curricula with international research standards.</p>
<p>The plan prioritizes STEM fields, climate science in the Himalayas, and digital humanities starting next academic semester.</p>
<p>Vice Chancellor Prof. Dr. Keshar Jung Baral emphasized that the reforms will make TU degrees compatible with credit transfer systems at partner universities in Europe and North America.</p>""",
            "tags": [tags["Nepal"], tags["Education"], tags["Kathmandu"]],
            "status": "published",
            "img_seed": 901
        },
        {
            "title": "SEE 2026 Results Announced: 78% Pass Rate Marks Highest Achievement in Decade",
            "category": cats["Education"],
            "author": health_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 8900,
            "short_description": "The National Examination Board reports improved performance across all subjects, with Mathematics and Science showing significant gains.",
            "content": """<p><strong>Kathmandu:</strong> The National Examination Board (NEB) announced the results of the Secondary Education Examination (SEE) 2026, with a record 78% pass rate.</p>
<p>A total of 452,000 students appeared for the examination, with 16,000 achieving GPA 4.0 (A+). Rural schools showed the most improvement, narrowing the urban-rural performance gap.</p>
<p>The Education Minister congratulated students and teachers, announcing new scholarship programs for top performers from disadvantaged backgrounds.</p>""",
            "tags": [tags["Nepal"], tags["Education"]],
            "status": "published",
            "img_seed": 902
        },
        {
            "title": "Nepal Government Launches Free Coding Bootcamp for 10,000 Youth in All 7 Provinces",
            "category": cats["Education"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 4780,
            "short_description": "Six-month intensive program covers Python, JavaScript, cloud computing, and mobile app development with guaranteed internship placements.",
            "content": """<p><strong>Kathmandu:</strong> The Ministry of Youth and Sports launched an ambitious free coding bootcamp program targeting 10,000 young Nepalis across all seven provinces.</p>
<p>The program, developed in partnership with leading IT companies including F1Soft, Leapfrog Technology, and CloudFactory, will offer six-month intensive training in modern software development.</p>
<p>Graduates will receive guaranteed internship placements at partner companies, with top performers offered full-time employment.</p>""",
            "tags": [tags["Nepal"], tags["Education"], tags["AI-Tech"], tags["StartUp"]],
            "status": "published",
            "img_seed": 903
        },

        # ---- OPINION ----
        {
            "title": "Opinion: Navigating Nepal's Tech Renaissance – Empowering Youth and Local Innovation",
            "category": cats["Opinion"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 2310,
            "short_description": "An insightful commentary on how Nepal can leverage its growing tech workforce to become a regional software services powerhouse.",
            "content": """<p>Nepal stands at a unique historical crossroads. With a youthful population, fluent English literacy, and rapid internet adoption, our nation holds immense potential to transition from remittance reliance to a digital knowledge economy.</p>
<p>To capitalize on this moment, public and private stakeholders must invest aggressively in high-speed digital infrastructure, incubator seed funding, and policy stability.</p>
<p>The success of companies like F1Soft, Fusemachines, and CloudFactory proves that Nepali talent can compete globally. What we need now is scale – and the government's Digital Nepal Framework could be the catalyst.</p>""",
            "tags": [tags["Nepal"], tags["Economy"], tags["AI-Tech"]],
            "status": "published",
            "img_seed": 1001
        },
        {
            "title": "Editorial: Why Nepal Must Prioritize Climate Resilience in National Budget Allocation",
            "category": cats["Opinion"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 1890,
            "short_description": "A critical analysis of Nepal's climate vulnerability and the urgent need for dedicated adaptation funding in the upcoming fiscal budget.",
            "content": """<p>As glacial lakes swell and monsoon patterns become increasingly unpredictable, Nepal faces an existential climate crisis that demands immediate fiscal attention.</p>
<p>The upcoming national budget must allocate at least 5% of GDP to climate adaptation measures, including early warning systems, flood-resistant infrastructure, and community relocation programs for the most vulnerable settlements.</p>
<p>Our Himalayan nation has contributed negligibly to global emissions but bears a disproportionate burden of climate change impacts. This moral argument must be central to our international advocacy.</p>""",
            "tags": [tags["Nepal"], tags["ClimateChange"], tags["Budget2026"], tags["Environment"]],
            "status": "published",
            "img_seed": 1002
        },

        # ---- MORE BUSINESS ----
        {
            "title": "Nepal's First Unicorn? Fintech Startup eSewa Valued at $1 Billion After Series C Round",
            "category": cats["Business"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": True,
            "views_count": 7800,
            "short_description": "F1Soft International's digital wallet subsidiary crosses the billion-dollar valuation milestone, making history in Nepal's startup ecosystem.",
            "content": """<p><strong>Kathmandu:</strong> eSewa, Nepal's largest digital payment platform, has reportedly crossed the $1 billion valuation mark following its latest Series C funding round led by a consortium of Asian venture capital firms.</p>
<p>The fintech giant, which processes over NPR 500 billion in annual transactions, plans to use the fresh capital to expand into cross-border remittance services and launch micro-lending products.</p>
<p>Industry analysts are calling this a watershed moment for Nepal's startup ecosystem, potentially attracting more international venture capital attention to the Himalayan nation.</p>""",
            "tags": [tags["Nepal"], tags["StartUp"], tags["Economy"], tags["Banking"]],
            "status": "published",
            "img_seed": 205
        },

        # ---- MORE TECH ----
        {
            "title": "Nepali AI Startup Fusemachines Opens Research Lab in Silicon Valley",
            "category": cats["Technology"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 3900,
            "short_description": "Founded by Nepali AI researcher Dr. Sameer Maskey, Fusemachines expands its global footprint with a new R&D center in Palo Alto.",
            "content": """<p><strong>Palo Alto:</strong> Fusemachines, the AI company founded by Nepali computer scientist Dr. Sameer Maskey, officially opened its new research laboratory in Silicon Valley.</p>
<p>The lab will focus on developing multilingual NLP models for low-resource languages, including Nepali, Maithili, and other South Asian languages.</p>
<p>Dr. Maskey stated that the company will continue to maintain its largest engineering team in Kathmandu, creating high-paying AI jobs for Nepali graduates.</p>""",
            "tags": [tags["Nepal"], tags["AI-Tech"], tags["StartUp"]],
            "status": "published",
            "img_seed": 104
        },

        # ---- MORE POLITICS ----
        {
            "title": "PM Addresses Nation on Economic Vision 2030: Focus on Self-Reliance and Green Growth",
            "category": cats["Politics"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 5200,
            "short_description": "The Prime Minister outlines a comprehensive five-year economic plan emphasizing import substitution, green energy exports, and digital economy targets.",
            "content": """<p><strong>Kathmandu:</strong> In a nationally televised address, the Prime Minister unveiled 'Economic Vision 2030,' a five-year strategic plan focused on achieving greater economic self-reliance.</p>
<p>Key pillars include reducing trade deficit by 40% through import substitution in agriculture and light manufacturing, tripling hydropower electricity exports, and creating 500,000 new tech-sector jobs.</p>
<p>The PM emphasized that Nepal must move beyond its reliance on remittances and tourism to build a resilient, diversified economy.</p>""",
            "tags": [tags["Nepal"], tags["Economy"], tags["Parliament"]],
            "status": "published",
            "img_seed": 405
        },

        # ---- MORE LIFESTYLE ----
        {
            "title": "Everest Base Camp Trek Gets Solar-Powered WiFi and Emergency SOS Stations",
            "category": cats["Lifestyle"],
            "author": editor_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 4560,
            "short_description": "New infrastructure installations along the world's most famous trek enhance safety and connectivity for trekkers at altitudes above 4,000 meters.",
            "content": """<p><strong>Lukla:</strong> The Sagarmatha National Park Authority has completed the installation of 25 solar-powered WiFi hotspots and emergency SOS stations along the Everest Base Camp trekking route.</p>
<p>Trekkers can now access free 4G connectivity at key rest stops and send automated distress signals to rescue coordination centers in Kathmandu with a single button press.</p>
<p>The initiative was funded through a partnership between the Nepal Tourism Board and global mountaineering safety organizations.</p>""",
            "tags": [tags["Nepal"], tags["Everest"], tags["Tourism"], tags["Infrastructure"]],
            "status": "published",
            "img_seed": 804
        },

        # ---- DRAFT ARTICLE ----
        {
            "title": "Draft Article: Upcoming Fiscal Year Budget Policy Priorities and Taxation Framework",
            "category": cats["Business"],
            "author": admin_user,
            "is_featured": False,
            "is_breaking": False,
            "views_count": 12,
            "short_description": "Pre-budget consultation draft outline currently under review by Ministry of Finance working group.",
            "content": """<p>This draft document outlines proposed tax exemptions for renewable energy assembly plants and agricultural equipment imports. Details will be finalized after the parliamentary consultation process.</p>""",
            "tags": [tags["Budget2026"]],
            "status": "draft",
            "img_seed": None
        },
    ]

    img_counter = 0
    for idx, data in enumerate(sample_articles):
        art_tags = data.pop("tags")
        img_seed = data.pop("img_seed", None)
        published_offset = timedelta(hours=idx * 3, minutes=idx * 7)
        data["published_at"] = timezone.now() - published_offset

        art, created = Article.objects.get_or_create(
            title=data["title"],
            defaults=data
        )
        art.tags.set(art_tags)

        # Download and attach placeholder featured image
        if created and img_seed and not art.featured_image:
            img_counter += 1
            print(f"  [{img_counter}] Downloading image for: {art.title[:60]}...")
            img_content = download_placeholder_image(800, 450, seed=img_seed)
            if img_content:
                art.featured_image.save(f"article_{img_seed}.jpg", img_content, save=True)

    print(f"  Created/updated {len(sample_articles)} articles.")

    # ==========================================
    # 6. BREAKING NEWS
    # ==========================================
    print("\n[6/10] Creating breaking news ticker items...")

    breaking_items = [
        "Government Unveils Landmark Digital Nepal Framework 2026 for High-Speed 5G Connectivity",
        "Nepal National Cricket Team Triumphs Over UAE in Thrilling T20 Series Final",
        "Nepal Hydro Power Sector Attracts $1.2 Billion FDI Investment Commitment",
        "Nepal and India Sign Historic Cross-Border Railway Agreement in New Delhi",
        "Nepali Film 'Pahad Ko Geet' Wins Best Foreign Language Film at Venice Festival",
        "Nepal U-23 Football Squad Advances to Asian Games Semi-Final for First Time",
    ]

    for bt_title in breaking_items:
        linked_article = Article.objects.filter(
            title__icontains=bt_title[:40], status='published'
        ).first()
        BreakingNews.objects.get_or_create(
            title=bt_title,
            defaults={'article': linked_article, 'is_active': True}
        )
    print(f"  Created {len(breaking_items)} breaking news items.")

    # ==========================================
    # 7. PHOTO GALLERIES
    # ==========================================
    print("\n[7/10] Creating photo galleries...")

    galleries_data = [
        {
            'title': 'Grand Celebrations across Kathmandu for National Cultural Heritage Day',
            'description': 'A vibrant photo exhibition capturing traditional Newari Lakhey dances, illuminated Durbar Squares, and musical processions across Lalitpur and Bhaktapur.',
            'category': cats["Entertainment"],
            'views_count': 3420,
            'cover_seed': 510,
        },
        {
            'title': 'Stunning Aerial Views of Annapurna Range After Fresh Snowfall',
            'description': 'Breathtaking drone photography capturing the pristine beauty of the Annapurna massif, Machapuchre, and Dhaulagiri following early autumn snowfall.',
            'category': cats["Lifestyle"],
            'views_count': 5680,
            'cover_seed': 511,
        },
        {
            'title': 'Inside Nepal\'s First Robotic Surgery Center at Grande Hospital',
            'description': 'An exclusive photo tour of the state-of-the-art da Vinci surgical system and operating theater at Grande International Hospital, Kathmandu.',
            'category': cats["Health"],
            'views_count': 2340,
            'cover_seed': 512,
        },
        {
            'title': 'Historic Moments: Nepal vs UAE T20 Cricket Final in Photos',
            'description': 'Capture the electric atmosphere at TU Cricket Ground as Nepal clinches a historic T20 series victory against the UAE.',
            'category': cats["Sports"],
            'views_count': 7890,
            'cover_seed': 513,
        },
    ]

    for gdata in galleries_data:
        cover_seed = gdata.pop('cover_seed')
        gal, created = PhotoGallery.objects.get_or_create(
            title=gdata['title'],
            defaults={**gdata, 'status': 'published'}
        )
        if created:
            img = download_placeholder_image(1200, 675, seed=cover_seed)
            if img:
                gal.cover_image.save(f"gallery_cover_{cover_seed}.jpg", img, save=True)

    print(f"  Created {len(galleries_data)} photo galleries.")

    # ==========================================
    # 8. VIDEOS
    # ==========================================
    print("\n[8/10] Creating video news entries...")

    videos_data = [
        {
            'title': 'Watch: Highlights of Nepal vs UAE T20 Trophy Victory at Kirtipur',
            'youtube_url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            'description': 'Catch all the key wickets, boundary hits, and thrilling final overs from the T20 International Series Final.',
            'category': cats["Sports"],
            'views_count': 8200,
        },
        {
            'title': 'Special Report: How Nepal\'s Hydropower Projects Are Powering the Region',
            'youtube_url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            'description': 'Documentary exploring the engineering marvels of Karnali and Upper Tamakoshi hydro developments.',
            'category': cats["Business"],
            'views_count': 4850,
        },
        {
            'title': 'Inside the Digital Nepal Framework: What 5G Means for Every Citizen',
            'youtube_url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            'description': 'An in-depth video explainer on the government\'s ambitious plan to bring high-speed connectivity to all 77 districts.',
            'category': cats["Technology"],
            'views_count': 3200,
        },
        {
            'title': 'Venice Film Festival: Nepali Film \'Pahad Ko Geet\' Wins Historic Award',
            'youtube_url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            'description': 'Watch the award ceremony moments, director interview, and behind-the-scenes footage from Venice.',
            'category': cats["Entertainment"],
            'views_count': 6100,
        },
        {
            'title': 'Nepal U-23 Football: Road to Asian Games Semi-Final Documentary',
            'youtube_url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            'description': 'From qualifiers to the historic quarter-final win over Thailand – the complete journey of Nepal\'s young football stars.',
            'category': cats["Sports"],
            'views_count': 5400,
        },
        {
            'title': 'Annapurna Circuit 2026: A Visual Trekking Guide',
            'youtube_url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            'description': 'A cinematic 4K journey through Asia\'s top trekking destination with practical tips for first-time trekkers.',
            'category': cats["Lifestyle"],
            'views_count': 4300,
        },
    ]

    for vdata in videos_data:
        Video.objects.get_or_create(
            title=vdata['title'],
            defaults={**vdata, 'is_published': True}
        )
    print(f"  Created {len(videos_data)} video entries.")

    # ==========================================
    # 9. COMMENTS
    # ==========================================
    print("\n[9/10] Creating reader comments...")

    comment_articles = Article.objects.filter(status='published').order_by('-views_count')[:8]

    comments_data = [
        ("Ram Bahadur Thapa", "ram.thapa@gmail.com", "Very encouraging news for Nepal! Digital governance will save so much time for citizens in remote districts.", "approved"),
        ("Priya Karki", "priya.karki@outlook.com", "Hope the implementation timeline is strictly monitored. Excellent reporting by Nepal News Daily team!", "approved"),
        ("Sujan Shrestha", "sujan.shr@gmail.com", "This is exactly what Nepal needs. The future is digital and we must embrace it fully.", "approved"),
        ("Mina Tamang", "mina.tmg@yahoo.com", "Great coverage! I shared this article with my friends abroad. They were impressed by Nepal's progress.", "approved"),
        ("Dipesh Maharjan", "dipesh.m@hotmail.com", "The cricket victory was incredible! I was at the stadium and the atmosphere was unbelievable.", "approved"),
        ("Sarina Rai", "sarina.rai@gmail.com", "Beautiful article about the Annapurna Circuit. Planning my trek next month!", "approved"),
        ("Kiran Bhattarai", "kiran.b@outlook.com", "More investment in hydropower is the key to Nepal's energy independence. Great analysis.", "approved"),
        ("Anonymous User", "user99@yahoo.com", "Check out this website link http://spam-example.com", "pending"),
        ("Rekha Sharma", "rekha.s@gmail.com", "The Venice Film Festival win is a proud moment for all of us. Congratulations to the entire team!", "approved"),
        ("Anil Pokhrel", "anil.pk@gmail.com", "Nepal's football team is making us proud. What a time to be alive!", "approved"),
    ]

    for idx, (name, email, comment_text, status) in enumerate(comments_data):
        if idx < len(comment_articles):
            Comment.objects.get_or_create(
                article=comment_articles[idx],
                name=name,
                email=email,
                defaults={'comment': comment_text, 'status': status}
            )
    print(f"  Created {len(comments_data)} comments.")

    # ==========================================
    # 10. CONTACT MESSAGES & SUBSCRIBERS
    # ==========================================
    print("\n[10/10] Creating contact messages and subscribers...")

    messages_data = [
        ("Bikash Shrestha", "info@nepalbiz.com", "Press Release Submission - Tech Summit 2026",
         "Respected Editor, We would like to submit our press release regarding the upcoming ICT Conference in Pokhara next month. Kindly contact us for details."),
        ("Samantha Lee", "samantha@travelasia.com", "Partnership Inquiry for Tourism Section",
         "Hi, I represent TravelAsia magazine and we'd like to explore content partnership opportunities for your Lifestyle & Tourism section. Please let us know your editorial rates."),
        ("Dr. Ramesh Adhikari", "ramesh.ad@tumed.edu.np", "Correction Request - Health Article",
         "Dear Editorial Team, In your recent article about telemedicine services, the hospital name mentioned needs a minor correction. Please contact me for accurate details."),
    ]

    for name, email, subject, message in messages_data:
        ContactMessage.objects.get_or_create(
            email=email,
            subject=subject,
            defaults={'name': name, 'message': message, 'is_read': False}
        )

    subscribers_emails = [
        "reader.sub1@gmail.com", "reader.sub2@outlook.com", "news.fan@yahoo.com",
        "daily.reader@gmail.com", "tech.enthusiast@outlook.com",
        "sports.lover@gmail.com", "kathmandu.resident@gmail.com",
    ]
    for sub_email in subscribers_emails:
        Subscriber.objects.get_or_create(email=sub_email, defaults={'is_active': True})

    print(f"  Created {len(messages_data)} contact messages and {len(subscribers_emails)} subscribers.")

    # ==========================================
    # SUMMARY
    # ==========================================
    total_articles = Article.objects.count()
    published = Article.objects.filter(status='published').count()
    print("\n" + "=" * 60)
    print(f"  SEEDING COMPLETE!")
    print(f"  Total Articles: {total_articles} ({published} published)")
    print(f"  Categories: {Category.objects.count()}")
    print(f"  Tags: {Tag.objects.count()}")
    print(f"  Authors: {AuthorProfile.objects.count()}")
    print(f"  Galleries: {PhotoGallery.objects.count()}")
    print(f"  Videos: {Video.objects.count()}")
    print(f"  Breaking News: {BreakingNews.objects.count()}")
    print(f"  Comments: {Comment.objects.count()}")
    print(f"  Subscribers: {Subscriber.objects.count()}")
    print(f"\n  Login: username='admin', password='adminpassword123'")
    print("=" * 60)


if __name__ == '__main__':
    create_seed_data()
