"""État partagé du bot : client, boucle, config active, config vivante de l'appli."""


_app_cfg = None          # config « vivante » de l'appli (config_data), posée au démarrage de l'UI

bot_config = {}

bot = None; bot_loop = None
