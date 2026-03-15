
import requests
from textblob import TextBlob
from config.config import news_api_key

def get_sentiment(asset):

    url = f"https://newsapi.org/v2/everything?q={asset}&apiKey={news_api_key}"

    r = requests.get(url).json()

    scores = []

    for article in r.get("articles", [])[:10]:

        text = article["title"]

        polarity = TextBlob(text).sentiment.polarity

        scores.append(polarity)

    if len(scores) == 0:
        return 0

    return sum(scores)/len(scores)
