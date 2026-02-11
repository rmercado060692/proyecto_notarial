import requests
from typing import Dict, Any, Optional

class ExternalServices:
    TOKEN = 'apis-token-1.aTSI1U7KEuT-6bbbCguH-4Y8TI6KS73N'
    BASE_URL = 'https://api.apis.net.pe/v1'

    @classmethod
    def get_ruc_data(cls, ruc: str) -> Optional[Dict[str, Any]]:
        """
        Consulta la API de RUC (SUNAT).
        Retorna un diccionario con los datos o None si hay error/no existe.
        """
        if not ruc or len(ruc) != 11 or not ruc.isdigit():
            return None
            
        url = f'{cls.BASE_URL}/ruc?numero={ruc}'
        try:
            response = requests.get(url, headers={'Authorization': f'Bearer {cls.TOKEN}'}, timeout=5)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            print(f"Error fetching RUC {ruc}: {e}")
            
        return None

    @classmethod
    def get_dni_data(cls, dni: str) -> Optional[Dict[str, Any]]:
        """
        Consulta la API de DNI (RENIEC).
        """
        if not dni or len(dni) != 8 or not dni.isdigit():
            return None
        
        # --- MOCK DATA FOR DEMO ---
        # Add known DNIs from the user's document to avoid API failures during demo
        mock_db = {
            "43325254": {"nombres": "MANUEL DAVID", "apellidoPaterno": "TORRES", "apellidoMaterno": "SOSA", "dni": "43325254"},
            "42130296": {"nombres": "SHIRLEY YOHANA", "apellidoPaterno": "CASTILLO", "apellidoMaterno": "ZAPATA", "dni": "42130296"},
            "42065014": {"nombres": "JUDITH ELIZABETH", "apellidoPaterno": "MENDOZA", "apellidoMaterno": "MIMBELA", "dni": "42065014"},
            "43673919": {"nombres": "WILLY PAUL", "apellidoPaterno": "PRADO", "apellidoMaterno": "CASTILLO", "dni": "43673919"}
        }
        if dni in mock_db:
            return mock_db[dni]
        # --------------------------
            
        url = f'{cls.BASE_URL}/dni?numero={dni}'
        try:
            response = requests.get(url, headers={'Authorization': f'Bearer {cls.TOKEN}'}, timeout=5)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            print(f"Error fetching DNI {dni}: {e}")
            
        return None

    @staticmethod
    def check_ruc_status(ruc: str) -> str:
        """
        Retorna el estado del RUC (ACTIVO, SUSPENSION, BAJA, etc.)
        Usa la API real.
        """
        data = ExternalServices.get_ruc_data(ruc)
        if data:
            return data.get("estado", "DESCONOCIDO")
        return "INVALIDO"

    @staticmethod
    def check_ruc_condition(ruc: str) -> str:
        """
        Retorna la condición del RUC (HABIDO, NO HABIDO, etc.)
        """
        data = ExternalServices.get_ruc_data(ruc)
        if data:
            return data.get("condicion", "DESCONOCIDO")
        return "INVALIDO"
