import requests
import base64
import time
from typing import List, Dict, Optional

class OPSClient:
    def __init__(self, consumer_key: str, consumer_secret: str):
        self.consumer_key = consumer_key
        self.consumer_secret = consumer_secret
        self.base_url = "https://ops.epo.org/3.2/rest-services"
        self.auth_url = "https://ops.epo.org/3.2/auth/accesstoken"
        self._token = None
        self._token_expiry = 0

    def _get_token(self):
        if self._token and time.time() < self._token_expiry:
            return self._token

        auth_header = base64.b64encode(f"{self.consumer_key}:{self.consumer_secret}".encode()).decode()
        headers = {
            "Authorization": f"Basic {auth_header}",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        data = {"grant_type": "client_credentials"}
        
        response = requests.post(self.auth_url, headers=headers, data=data)
        response.raise_for_status()
        
        token_data = response.json()
        self._token = token_data["access_token"]
        # Expire slightly early to be safe (token usually lasts 20 min)
        self._token_expiry = time.time() + int(token_data["expires_in"]) - 60
        return self._token

    def _get_headers(self):
        return {
            "Authorization": f"Bearer {self._get_token()}",
            "Accept": "application/json"
        }

    def search_family(self, reference_number: str) -> List[Dict]:
        """
        Search for simple family members of a given reference (e.g., PCT or Publication number).
        """
        # Normalize reference for OPS (e.g., WO2023123456)
        normalized = reference_number.replace("/", "").replace(" ", "")
        
        # We use the family endpoint
        url = f"{self.base_url}/family/publication/epodoc/{normalized}/biblio"
        response = requests.get(url, headers=self._get_headers())
        
        if response.status_code == 404:
            # Try alternate format if failed
            url = f"{self.base_url}/family/publication/docdb/{normalized}/biblio"
            response = requests.get(url, headers=self._get_headers())
        
        response.raise_for_status()
        data = response.json()
        
        members = []
        # Extract members from the complex OPS JSON structure
        try:
            family_members = data.get('ops:world-patent-data', {}).get('ops:patent-family', {}).get('ops:family-member', [])
            if isinstance(family_members, dict): # Only one member
                family_members = [family_members]
                
            for member in family_members:
                pub_ref = member.get('publication-reference', {})
                doc_id = pub_ref.get('document-id', [{}])[0]
                
                doc_number = doc_id.get('doc-number', {}).get('$')
                country = doc_id.get('country', {}).get('$')
                kind = doc_id.get('kind', {}).get('$')
                
                if doc_number and country:
                    members.append({
                        "id": f"{country}{doc_number}{kind or ''}",
                        "country": country,
                        "number": doc_number,
                        "kind": kind,
                        "title": self._extract_title(member)
                    })
        except Exception as e:
            print(f"Error parsing family data: {e}")
            
        return members

    def _extract_title(self, member_data):
        titles = member_data.get('priority-active-indicator', {}) # Placeholder logic
        # OPS structure is deep, this is a simplified extraction
        return "Patent Document" # Default title

    def get_claims(self, doc_id: str) -> Dict[str, str]:
        """
        Retrieves claims for a specific document.
        Tries multiple formats (docdb, epodoc) to ensure success.
        """
        # Try DOCDB first (often works better with kind codes)
        url = f"{self.base_url}/published-data/publication/docdb/{doc_id}/claims"
        response = requests.get(url, headers=self._get_headers())
        
        if response.status_code != 200:
            # Fallback to EPODOC (try without kind code if possible)
            # Remove last 2 chars if they look like a kind code (e.g., A1, B2)
            base_id = doc_id
            if len(doc_id) > 4 and doc_id[-2].isalpha() and doc_id[-1].isdigit():
                base_id = doc_id[:-2]
            
            url = f"{self.base_url}/published-data/publication/epodoc/{base_id}/claims"
            response = requests.get(url, headers=self._get_headers())

        if response.status_code != 200:
            return {}

        data = response.json()
        claims_dict = {}
        
        try:
            # Parse claims from JSON
            world_data = data.get('ops:world-patent-data', {})
            claims_data = world_data.get('ops:claims', [])
            if isinstance(claims_data, dict):
                claims_data = [claims_data]
                
            for claim_set in claims_data:
                lang = claim_set.get('@lang', 'unknown')
                # Extract claim text - this might need more robust XML/JSON parsing 
                # as OPS often returns nested structures or raw text
                text = ""
                # Simple extraction of text parts
                # (In a real scenario, we'd iterate through all <claim-text> elements)
                claims_list = claim_set.get('claim', [])
                if isinstance(claims_list, dict):
                    claims_list = [claims_list]
                
                for c in claims_list:
                    c_num = c.get('@num', '?')
                    c_text_parts = c.get('claim-text', [])
                    if isinstance(c_text_parts, str):
                        c_text_parts = [c_text_parts]
                    
                    text += f"Claim {c_num}: {' '.join(c_text_parts)}\n\n"
                
                claims_dict[lang] = text.strip()
        except Exception as e:
            print(f"Error parsing claims: {e}")
            
        return claims_dict
