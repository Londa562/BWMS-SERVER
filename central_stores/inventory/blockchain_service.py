import json
import os
from web3 import Web3
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

class BlockchainService:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            try:
                cls._instance = super().__new__(cls)
                cls._instance.w3 = Web3(Web3.HTTPProvider(settings.WEB3_PROVIDER_URL))
                
                if not cls._instance.w3.is_connected():
                    raise ConnectionError("Could not connect to the Web3 provider.")

                contract_path = os.path.join(
                    settings.BASE_DIR.parent, 
                    'blockchain/artifacts/contracts/InventoryLedger.sol/InventoryLedger.json'
                )
                
                with open(contract_path) as f:
                    contract_data = json.load(f)
                
                cls._instance.contract = cls._instance.w3.eth.contract(
                    address=settings.CONTRACT_ADDRESS,
                    abi=contract_data['abi']
                )
                
                # This account acts as the service's identity on the blockchain
                cls._instance.service_account = cls._instance.w3.eth.account.from_key(settings.SERVICE_PRIVATE_KEY)

            except (AttributeError, FileNotFoundError, ImproperlyConfigured) as e:
                # In a real app, you'd log this error more formally
                print(f"FATAL: Failed to initialize BlockchainService. Check settings.py and contract artifacts. Error: {e}")
                # Prevent use of a partially initialized or uninitialized service
                cls._instance = None
                raise ConnectionError(f"Failed to initialize BlockchainService: {e}") from e

        return cls._instance
    
    def log_action(self, item_id, quantity, action_type):
        """Logs a generic action to the blockchain using the central service account."""
        tx = self.contract.functions.logAction(
            item_id,
            quantity,
            action_type
        ).build_transaction({
            'from': self.service_account.address,
            'nonce': self.w3.eth.get_transaction_count(self.service_account.address),
            'gas': 2000000,
            'gasPrice': self.w3.eth.gas_price
        })
        
        signed_tx = self.w3.eth.account.sign_transaction(tx, self.service_account.key)
        tx_hash = self.w3.eth.send_raw_transaction(signed_tx.rawTransaction)
        return tx_hash.hex()