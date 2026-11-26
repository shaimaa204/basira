# Basira database schema

## category_translation (table, 71 rows)
- product_category_name (VARCHAR) e.g. beleza_saude, informatica_acessorios, automotivo
- product_category_name_english (VARCHAR) e.g. health_beauty, computers_accessories, auto

## customers (table, 99,441 rows)
- customer_id (VARCHAR) e.g. 06b8999e2fba1a1fbc88172c00ba8bc7, 18955e83d337fd6b2def6b18a428ac77, 4e7b3e00288586ebd08712fdd0374a03
- customer_unique_id (VARCHAR) e.g. 861eff4711a542e4b93843c6dd7febb0, 290c77bc529b7ac935b93aa66c333dc3, 060e732b5b29e8181a18229c7b0b2b5e
- customer_zip_code_prefix (BIGINT) e.g. 14409, 9790, 1151
- customer_city (VARCHAR) e.g. franca, sao bernardo do campo, sao paulo
- customer_state (VARCHAR) e.g. SP, SC, MG

## geolocation (table, 1,000,163 rows)
- geolocation_zip_code_prefix (VARCHAR) e.g. 05272, 05265, 05223
- geolocation_lat (DOUBLE) e.g. -23.98567741993188, -23.948228210658428, -23.935337077442394
- geolocation_lng (DOUBLE) e.g. -46.6130047693893, -46.7913140293111, -46.740857144324536
- geolocation_city (VARCHAR) e.g. macae, macaé, carapebus
- geolocation_state (VARCHAR) e.g. RJ, ES, MG

## order_items (table, 112,650 rows)
- order_id (VARCHAR) e.g. 00010242fe8c5a6d1ba2dd792cb16214, 00018f77f2f0320c557190d7a144bdd3, 000229ec398224ef6ca0657da4fc703e
- order_item_id (BIGINT) e.g. 1, 2, 3
- product_id (VARCHAR) e.g. 4244733e06e7ecb4970a6e2683c13e61, e5f2d52b802189ee658865ca93d83a8f, c777355d18b72b67abbeef9df44fd0fd
- seller_id (VARCHAR) e.g. 48436dade18ac8b2bce089ec2a041202, dd7ddc04e1b6c2c614352b383efe2d36, 5b51032eddd242adc84c38acab88f23d
- shipping_limit_date (TIMESTAMP) e.g. 2017-09-19 09:45:35, 2017-05-03 11:05:13, 2018-01-18 14:48:30
- price (DOUBLE) e.g. 58.9, 239.9, 199.0
- freight_value (DOUBLE) e.g. 13.29, 19.93, 17.87

## orders (table, 99,441 rows)
- order_id (VARCHAR) e.g. e481f51cbdc54678b7cc49136f2d6af7, 53cdb2fc8bc7dce0b6741e2150273451, 47770eb9100c2d0c44946d9cf07ec65d
- customer_id (VARCHAR) e.g. 9ef432eb6251297304e76186b10a928d, b0830fb4747a6c6d20dea0b8c802d7ef, 41ce2a54c0b03bf3443c3d931a367089
- order_status (VARCHAR) e.g. delivered, invoiced, shipped
- order_purchase_timestamp (TIMESTAMP) e.g. 2017-10-02 10:56:33, 2018-07-24 20:41:37, 2018-08-08 08:38:49
- order_approved_at (TIMESTAMP) e.g. 2017-10-02 11:07:15, 2018-07-26 03:24:27, 2018-08-08 08:55:23
- order_delivered_carrier_date (TIMESTAMP) e.g. 2017-10-04 19:55:00, 2018-07-26 14:31:00, 2018-08-08 13:50:00
- order_delivered_customer_date (TIMESTAMP) e.g. 2017-10-10 21:25:13, 2018-08-07 15:27:45, 2018-08-17 18:06:29
- order_estimated_delivery_date (TIMESTAMP) e.g. 2017-10-18 00:00:00, 2018-08-13 00:00:00, 2018-09-04 00:00:00

## payments (table, 103,886 rows)
- order_id (VARCHAR) e.g. b81ef226f3fe1789b1e8b2acac839d17, a9810da82917af2d9aefd1278f1dcfa0, 25e8ea4e93396b6fa0d3dd708e76c1bd
- payment_sequential (BIGINT) e.g. 1, 2, 4
- payment_type (VARCHAR) e.g. credit_card, boleto, voucher
- payment_installments (BIGINT) e.g. 8, 1, 2
- payment_value (DOUBLE) e.g. 99.33, 24.39, 65.71

## products (table, 32,951 rows)
- product_id (VARCHAR) e.g. 1e9e8ef04dbcff4541ed26657ea517e5, 3aa071139cb16b67ca9e5dea641aaa2f, 96bd76ec8810374ed1b65e291975717f
- product_category_name (VARCHAR) e.g. perfumaria, artes, esporte_lazer
- product_name_lenght (BIGINT) e.g. 40, 44, 46
- product_description_lenght (BIGINT) e.g. 287, 276, 250
- product_photos_qty (BIGINT) e.g. 1, 4, 2
- product_weight_g (BIGINT) e.g. 225, 1000, 154
- product_length_cm (BIGINT) e.g. 16, 30, 18
- product_height_cm (BIGINT) e.g. 10, 18, 9
- product_width_cm (BIGINT) e.g. 14, 20, 15

## reviews (table, 99,224 rows)
- review_id (VARCHAR) e.g. 7bc2406110b926393aa56f80a40eba40, 80e641a11e56f04c1ad469d5645fdfde, 228ce5500dc1d8e020d8d1322874b6f0
- order_id (VARCHAR) e.g. 73fc7af87114b39712e6da79b0a377eb, a548910a1c6147796b98fdf73dbeba33, f9e4b658b201a9f2ecdecbb34bed034b
- review_score (BIGINT) e.g. 4, 5, 1
- review_comment_title (VARCHAR) e.g. recomendo, Super recomendo, Não chegou meu produto 
- review_comment_message (VARCHAR) e.g. Recebi bem antes do prazo estipulado., Parabéns lojas lannister adorei comprar , aparelho eficiente. no site a marca do a
- review_creation_date (TIMESTAMP) e.g. 2018-01-18 00:00:00, 2018-03-10 00:00:00, 2018-02-17 00:00:00
- review_answer_timestamp (TIMESTAMP) e.g. 2018-01-18 21:46:59, 2018-03-11 03:05:13, 2018-02-18 14:36:24

## sellers (table, 3,095 rows)
- seller_id (VARCHAR) e.g. 3442f8959a84dea7ee197c632cb2df15, d1b65fc7debc3361ea86b5f14c68d2e2, ce3ad9de960102d0677a81f5d0bb7b2d
- seller_zip_code_prefix (BIGINT) e.g. 13023, 13844, 20031
- seller_city (VARCHAR) e.g. campinas, mogi guacu, rio de janeiro
- seller_state (VARCHAR) e.g. SP, RJ, PE

## sales (view, 112,650 rows)
- order_id (VARCHAR) e.g. 00010242fe8c5a6d1ba2dd792cb16214, 00018f77f2f0320c557190d7a144bdd3, 000229ec398224ef6ca0657da4fc703e
- order_status (VARCHAR) e.g. delivered, shipped, canceled
- order_purchase_timestamp (TIMESTAMP) e.g. 2017-09-13 08:59:02, 2017-04-26 10:53:06, 2018-01-14 14:33:31
- order_delivered_customer_date (TIMESTAMP) e.g. 2018-04-27 16:42:17, 2018-02-16 13:27:08, 2018-07-11 23:24:16
- order_estimated_delivery_date (TIMESTAMP) e.g. 2017-09-29 00:00:00, 2017-05-15 00:00:00, 2018-02-05 00:00:00
- customer_unique_id (VARCHAR) e.g. 871766c5855e863f6eccc05f988b23cb, eb28e67c4c0b83846050ddfb8a35d051, 3818d81c6709e39d06b2738a8d3a2474
- customer_city (VARCHAR) e.g. campos dos goytacazes, santa fe do sul, para de minas
- customer_state (VARCHAR) e.g. RJ, SP, MG
- product_id (VARCHAR) e.g. 4244733e06e7ecb4970a6e2683c13e61, e5f2d52b802189ee658865ca93d83a8f, c777355d18b72b67abbeef9df44fd0fd
- category (VARCHAR) e.g. office_furniture, housewares, home_confort
- seller_id (VARCHAR) e.g. 48436dade18ac8b2bce089ec2a041202, dd7ddc04e1b6c2c614352b383efe2d36, 5b51032eddd242adc84c38acab88f23d
- seller_state (VARCHAR) e.g. SP, MG, PR
- price (DOUBLE) e.g. 58.9, 239.9, 199.0
- freight_value (DOUBLE) e.g. 13.29, 19.93, 17.87
