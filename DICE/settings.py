from os import environ

"""
Spiegazione base:
- otree legge questo settings.py in directory padre
- cerca tutte le SESSION_CONFIG specifiche per il social scelto e cerca la app_sequence, ovvero il nome del folder che contiene l'app tipo Django
- se un SESSION_CONFIG non definsice alcune chiavi, queste sono prese da SESSION_CONFIG_DEFAULTS
- otree carica il package che ha l'__init__.py con tutta l'applicazione backend
- es. se scelto instagram -> usata SESSION_CONFIG con channel_type = "Insta" -> app_sequence = ['DICE'] -> carica DICE/__init__.py
- creata la session con create_session(subsession) 
  -> 

"""

SESSION_CONFIGS = [
    dict(
        name='Twitter',
        app_sequence=['DICE'],
        num_demo_participants=3,
        channel_type="Twitter", # "Twitter_Replies",
    ),
    dict(
        name='Instagram',
        app_sequence=['DICE'],
        num_demo_participants=3,
        channel_type="Insta",
    ),
    dict(
        name='Stories',
        app_sequence=['DICE'],
        num_demo_participants=3,
        channel_type="Stories",
        story_duration=7,  # seconds each story is displayed before auto-advancing
    ),
    dict(
        name='Linkedin',
        app_sequence=['DICE'],
        num_demo_participants=3,
        channel_type="Linkedin",
    ),
    dict(
        name='Generic',
        app_sequence=['DICE'],
        num_demo_participants=3,
        channel_type="Generic",
    ),
]

# if you set a property in SESSION_CONFIG_DEFAULTS, it will be inherited by all configs
# in SESSION_CONFIGS, except those that explicitly override it.
# the session config can be accessed from methods in your apps as self.session.config,
# e.g. self.session.config['participation_fee']

SESSION_CONFIG_DEFAULTS = dict(
    real_world_currency_per_point=1.00,
    participation_fee=0,
    title = '',
    full_name = '',
    eMail = '',
    study_name = 'A study about social media',
    channel_type = 'Twitter',
    #survey_link = 'https://unisg.qualtrics.com/jfe/form/SV_0DnMoLpM0VxjhrM', #https://polimi.eu.qualtrics.com/jfe/form/SV_eeS0tFcikR5hSrs
    #survey_link = 'https://polimi.eu.qualtrics.com/jfe/form/SV_eeS0tFcikR5hSrs',
    survey_link = '',
    dwell_threshold = 75,
    story_duration = 7,
    view_duration = 180,
    url_param = 'PROLIFIC_PID',
    skip_intro = False,
    skip_briefing = False,
    briefing = '', # '<h5>This could be your briefing</h5><p>Use HTML syntax to format your content to your liking.</p>',
    consent_form = '',
    #data_path=  "https://raw.githubusercontent.com/DICE-app/sample-feeds/refs/heads/main/feeds/sample_2x2_brand_safety.csv", #'DICE/static/data/sample_tweets.csv', #'DICE/static/data/9gag.csv', #  "https://raw.githubusercontent.com/Howquez/DICE/main/studies/frequency_capping/stimuli/brazil_pretest.csv",
    #data_path = "https://raw.githubusercontent.com/Alebrex99/DICE_v2/main/DICE/DICE/static/data/sample_feed_comments.csv",
    data_path = "https://raw.githubusercontent.com/analyticspeg/DICE_EXP_SEPT2026/refs/heads/main/DICE/DICE/static/data/sample_feed.csv",
    #data_path=  "DICE/static/data/sample_feed_comments.csv", #'DICE/static/data/sample_tweets.csv', #'DICE/static/data/9gag.csv', #  "https://raw.githubusercontent.com/Howquez/DICE/main/studies/frequency_capping/stimuli/brazil_pretest.csv",
    delimiter=';',
    sort_by='datetime',
    condition_col='condition',
    search_term = "@9GAG", #"'#Yosemite',

    # Legacy ?
    topics = True,
    # copy_text = '50M Jobseekers. <br><br> 150+ Job Boards. <br><br> One Click.',
    copy_text= '', # 'Happy<br>National<br>Fried Chicken<br>Day!',
    show_cta = False,
    cta_text = '', # 'Post Jobs Free',
    # landing_page = 'https://unisg.qualtrics.com/jfe/form/SV_0DnMoLpM0VxjhrM',

)

PARTICIPANT_FIELDS = ['tweets', 'finished']
SESSION_FIELDS = ['prolific_completion_url', 'completion_code']

ROOMS = [
    dict(
        name='dice',                       # va nell'URL: /room/dice/
        display_name='DICE Instagram study',
    ),
]


# ISO-639 code
# for example: de, fr, ja, ko, zh-hans
LANGUAGE_CODE = 'en'

# e.g. EUR, GBP, CNY, JPY
REAL_WORLD_CURRENCY_CODE = 'USD'
USE_POINTS = False

ADMIN_USERNAME = 'admin'
# for security, best to set admin password in an environment variable
ADMIN_PASSWORD = environ.get('OTREE_ADMIN_PASSWORD')

DEMO_PAGE_INTRO_HTML = """ Welcome """

SECRET_KEY = '8744261096089'
