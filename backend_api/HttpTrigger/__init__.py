import azure.functions as func
import logging

def main(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('HTTP trigger processed a request.')
    return func.HttpResponse("Hello from Azure Functions!", status_code=200)

