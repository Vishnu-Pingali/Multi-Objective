import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

def fetch_sota_papers():
    query = 'all:"spacecraft trajectory" AND (all:"optimization" OR all:"multi-objective")'
    url = f'http://export.arxiv.org/api/query?search_query={urllib.parse.quote(query)}&start=0&max_results=4&sortBy=submittedDate&sortOrder=descending'
    
    print(f"Fetching from: {url}")
    try:
        response = urllib.request.urlopen(url, timeout=10)
        xml_data = response.read()
        root = ET.fromstring(xml_data)
        
        ns = {'atom': 'http://www.w3.org/2005/Atom'}
        papers = []
        
        for entry in root.findall('atom:entry', ns):
            title = entry.find('atom:title', ns).text.strip().replace('\n', ' ')
            summary = entry.find('atom:summary', ns).text.strip().replace('\n', ' ')[:200] + "..."
            link = entry.find('atom:id', ns).text.strip()
            authors = [a.find('atom:name', ns).text for a in entry.findall('atom:author', ns)]
            
            papers.append({
                'title': title,
                'summary': summary,
                'link': link,
                'authors': ', '.join(authors)
            })
            
        for p in papers:
            print(f"- {p['title']}\n  {p['authors']}\n  {p['link']}\n")
            
    except Exception as e:
        print(f"Error fetching papers: {e}")

fetch_sota_papers()
