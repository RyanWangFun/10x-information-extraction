import xml.etree.ElementTree as ET
import json
import os

def parse_opml(opml_path):
    tree = ET.parse(opml_path)
    root = tree.getroot()
    body = root.find('body')
    
    feeds = []
    
    def process_outline(outline, category=None):
        text = outline.get('text')
        xml_url = outline.get('xmlUrl')
        # If it has xmlUrl, it's a feed
        if xml_url:
            feed = {
                "name": text,
                "url": xml_url,
                "category": category if category else "Uncategorized",
                "tags": [category.lower()] if category else []
            }
            feeds.append(feed)
        else:
            # It might be a folder/category
            # Check for nested outlines
            for child in outline.findall('outline'):
                # Use current text as category for children
                process_outline(child, category=text)

    # Top level outlines
    for outline in body.findall('outline'):
        process_outline(outline)
        
    return feeds

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    opml_path = os.path.join(base_dir, 'follow.opml')
    config_path = os.path.join(base_dir, 'config', 'feeds.json')
    
    if not os.path.exists(opml_path):
        print(f"Error: {opml_path} not found")
        return

    print(f"Parsing {opml_path}...")
    feeds = parse_opml(opml_path)
    print(f"Found {len(feeds)} feeds.")
    
    config_data = {"feeds": feeds}
    
    with open(config_path, 'w') as f:
        json.dump(config_data, f, indent=2, ensure_ascii=False)
    
    print(f"Successfully updated {config_path}")

if __name__ == "__main__":
    main()
