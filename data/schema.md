# Basira database schema

## category_translation (table, 71 rows)
- product_category_name (VARCHAR) e.g. beleza_saude, informatica_acessorios, automotivo
- product_category_name_english (VARCHAR) e.g. health_beauty, computers_accessories, auto

## customers (table, 99,441 rows)
- customer_id (VARCHAR)
- customer_unique_id (VARCHAR)
- customer_zip_code_prefix (BIGINT)
- customer_city (VARCHAR) e.g. franca, sao bernardo do campo, sao paulo
- customer_state (VARCHAR) e.g. SP, SC, MG

## geolocation (table, 1,000,163 rows)
- geolocation_zip_code_prefix (VARCHAR)
- geolocation_lat (DOUBLE)
- geolocation_lng (DOUBLE)
- geolocation_city (VARCHAR) e.g. santos, bertioga, caruara
- geolocation_state (VARCHAR) e.g. SP, PA, AP

## order_items (table, 112,650 rows)
- order_id (VARCHAR)
- order_item_id (BIGINT)
- product_id (VARCHAR)
- seller_id (VARCHAR)
- shipping_limit_date (TIMESTAMP) e.g. 2017-09-19 09:45:35, 2017-05-03 11:05:13, 2018-01-18 14:48:30
- price (DOUBLE) e.g. 58.9, 239.9, 199.0
- freight_value (DOUBLE) e.g. 13.29, 19.93, 17.87

## orders (table, 99,441 rows)
- order_id (VARCHAR)
- customer_id (VARCHAR)
- order_status (VARCHAR) e.g. delivered, invoiced, shipped
- order_purchase_timestamp (TIMESTAMP) e.g. 2017-10-02 10:56:33, 2018-07-24 20:41:37, 2018-08-08 08:38:49
- order_approved_at (TIMESTAMP) e.g. 2017-10-02 11:07:15, 2018-07-26 03:24:27, 2018-08-08 08:55:23
- order_delivered_carrier_date (TIMESTAMP) e.g. 2017-10-04 19:55:00, 2018-07-26 14:31:00, 2018-08-08 13:50:00
- order_delivered_customer_date (TIMESTAMP) e.g. 2017-10-10 21:25:13, 2018-08-07 15:27:45, 2018-08-17 18:06:29
- order_estimated_delivery_date (TIMESTAMP) e.g. 2017-10-18 00:00:00, 2018-08-13 00:00:00, 2018-09-04 00:00:00

## payments (table, 103,886 rows)
- order_id (VARCHAR)
- payment_sequential (BIGINT) e.g. 1, 2, 4
- payment_type (VARCHAR) e.g. credit_card, boleto, voucher
- payment_installments (BIGINT) e.g. 8, 1, 2
- payment_value (DOUBLE) e.g. 99.33, 24.39, 65.71

## products (table, 32,951 rows)
- product_id (VARCHAR)
- product_category_name (VARCHAR) e.g. perfumaria, artes, esporte_lazer
- product_name_lenght (BIGINT) e.g. 40, 44, 46
- product_description_lenght (BIGINT) e.g. 287, 276, 250
- product_photos_qty (BIGINT) e.g. 1, 4, 2
- product_weight_g (BIGINT) e.g. 225, 1000, 154
- product_length_cm (BIGINT) e.g. 16, 30, 18
- product_height_cm (BIGINT) e.g. 10, 18, 9
- product_width_cm (BIGINT) e.g. 14, 20, 15

## reviews (table, 99,224 rows)
- review_id (VARCHAR)
- order_id (VARCHAR)
- review_score (BIGINT) e.g. 4, 5, 1
- review_comment_title (VARCHAR) e.g. recomendo, Super recomendo, Não chegou meu produto 
- review_comment_message (VARCHAR) e.g. Recebi bem antes do prazo estipulado., Parabéns lojas lannister adorei comprar , aparelho eficiente. no site a marca do a
- review_creation_date (TIMESTAMP) e.g. 2018-01-18 00:00:00, 2018-03-10 00:00:00, 2018-02-17 00:00:00
- review_answer_timestamp (TIMESTAMP) e.g. 2018-01-18 21:46:59, 2018-03-11 03:05:13, 2018-02-18 14:36:24

## sellers (table, 3,095 rows)
- seller_id (VARCHAR)
- seller_zip_code_prefix (BIGINT)
- seller_city (VARCHAR) e.g. campinas, mogi guacu, rio de janeiro
- seller_state (VARCHAR) e.g. SP, RJ, PE

## sales (view, 112,650 rows)
- order_id (VARCHAR)
- order_status (VARCHAR) e.g. delivered, shipped, canceled
- order_purchase_timestamp (TIMESTAMP) e.g. 2017-09-13 08:59:02, 2017-04-26 10:53:06, 2018-01-14 14:33:31
- order_delivered_customer_date (TIMESTAMP) e.g. 2018-04-27 16:42:17, 2018-02-16 13:27:08, 2018-07-11 23:24:16
- order_estimated_delivery_date (TIMESTAMP) e.g. 2017-09-29 00:00:00, 2017-05-15 00:00:00, 2018-02-05 00:00:00
- customer_unique_id (VARCHAR)
- customer_city (VARCHAR) e.g. campos dos goytacazes, santa fe do sul, para de minas
- customer_state (VARCHAR) e.g. RJ, SP, MG
- product_id (VARCHAR)
- category (VARCHAR) e.g. office_furniture, housewares, home_confort
- seller_id (VARCHAR)
- seller_state (VARCHAR) e.g. SP, MG, PR
- price (DOUBLE) e.g. 58.9, 239.9, 199.0
- freight_value (DOUBLE) e.g. 13.29, 19.93, 17.87
