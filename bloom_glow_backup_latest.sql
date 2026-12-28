-- MySQL dump 10.13  Distrib 8.4.13, for Linux (x86_64)
--
-- Host: localhost    Database: bloom_glow
-- ------------------------------------------------------
-- Server version	8.4.13

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `customization_requests`
--

DROP TABLE IF EXISTS `customization_requests`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `customization_requests` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` varchar(50) NOT NULL,
  `product` varchar(150) NOT NULL,
  `colours` varchar(255) NOT NULL,
  `details` text,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `customization_requests`
--

LOCK TABLES `customization_requests` WRITE;
/*!40000 ALTER TABLE `customization_requests` DISABLE KEYS */;
INSERT INTO `customization_requests` VALUES (1,'BG8FE879117F','Petal Glow - Decorative Flower Candle','lavender','i want my candle in lavender colour','2026-12-01 11:50:32'),(2,'BGBC4E244470','Petal Glow - Decorative Flower Candle','red and black','i want that this','2026-12-05 17:10:16'),(3,'BGABDF35945F','Sunshine Bloom - Sunflower Bouquet','pink and red','i want my flower in pink and red combination','2026-12-07 13:52:14');
/*!40000 ALTER TABLE `customization_requests` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `order_items`
--

DROP TABLE IF EXISTS `order_items`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `order_items` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `product_name` varchar(150) NOT NULL,
  `product_image` varchar(255) DEFAULT NULL,
  `unit_price` decimal(10,2) NOT NULL,
  `quantity` int NOT NULL,
  `line_total` decimal(10,2) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `fk_order_items_order` (`order_id`),
  CONSTRAINT `fk_order_items_order` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=16 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `order_items`
--

LOCK TABLES `order_items` WRITE;
/*!40000 ALTER TABLE `order_items` DISABLE KEYS */;
INSERT INTO `order_items` VALUES (1,1,'Petal Glow - Decorative Flower Candle','images/ca2.jpg',100.00,1,100.00),(2,2,'Petal Glow - Decorative Flower Candle','images/ca2.jpg',100.00,1,100.00),(3,3,'Petal Glow - Decorative Flower Candle','images/ca2.jpg',100.00,1,100.00),(4,3,'Mini Flower Keychains - 4 Combo','images/bo5.jpg',200.00,1,200.00),(5,3,'Multicoloured Tulip Bouquet','images/bo4.jpg',1250.00,1,1250.00),(6,3,'Red & White Blossom','images/4.jpg',250.00,1,250.00),(7,4,'Petal Glow - Decorative Flower Candle','images/ca2.jpg',100.00,1,100.00),(8,4,'Mini Flower Keychains - 4 Combo','images/bo5.jpg',200.00,1,200.00),(9,4,'Multicoloured Tulip Bouquet','images/bo4.jpg',1250.00,1,1250.00),(10,4,'Red & White Blossom','images/4.jpg',250.00,1,250.00),(11,5,'Petal Glow - Decorative Flower Candle','images/ca2.jpg',100.00,1,100.00),(12,5,'Mini Flower Keychains - 4 Combo','images/bo5.jpg',200.00,1,200.00),(13,5,'Multicoloured Tulip Bouquet','images/bo4.jpg',1250.00,1,1250.00),(14,5,'Red & White Blossom','images/4.jpg',250.00,1,250.00),(15,6,'Sunshine Bloom - Sunflower Bouquet','images/bo2.jpg',350.00,1,350.00);
/*!40000 ALTER TABLE `order_items` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `order_tracking`
--

DROP TABLE IF EXISTS `order_tracking`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `order_tracking` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `status` varchar(100) NOT NULL,
  `note` text,
  `photo_path` varchar(255) DEFAULT NULL,
  `courier_name` varchar(100) DEFAULT NULL,
  `tracking_number` varchar(100) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `order_id` (`order_id`),
  CONSTRAINT `order_tracking_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `order_tracking`
--

LOCK TABLES `order_tracking` WRITE;
/*!40000 ALTER TABLE `order_tracking` DISABLE KEYS */;
INSERT INTO `order_tracking` VALUES (1,4,'Items Created','',NULL,NULL,NULL,'2026-11-30 16:15:12'),(2,4,'Customized','done',NULL,NULL,NULL,'2026-11-30 16:15:39'),(3,4,'Photo Sent','Finished product photo uploaded.','uploads/orders/1eb9ccf27bec42b1a0288174bdfd9118.png',NULL,NULL,'2026-11-30 16:15:59'),(4,5,'Completed','okey done',NULL,NULL,NULL,'2026-12-05 17:13:50'),(5,4,'Photo Sent','Finished product photo uploaded.','uploads/orders/927a651af07f4568a9faafbec88e7ceb.jpeg',NULL,NULL,'2026-12-05 17:13:58'),(6,6,'Packed','wait for order complition',NULL,NULL,NULL,'2026-12-07 13:53:48');
/*!40000 ALTER TABLE `order_tracking` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `orders`
--

DROP TABLE IF EXISTS `orders`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `orders` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_number` varchar(50) NOT NULL,
  `customer_id` int NOT NULL,
  `customer_name` varchar(100) NOT NULL,
  `phone` varchar(20) NOT NULL,
  `address` text NOT NULL,
  `city` varchar(150) NOT NULL,
  `pincode` varchar(15) NOT NULL,
  `latitude` decimal(10,7) DEFAULT NULL,
  `longitude` decimal(10,7) DEFAULT NULL,
  `total_amount` decimal(10,2) NOT NULL,
  `payment_method` varchar(20) NOT NULL,
  `payment_status` varchar(50) NOT NULL DEFAULT 'Pending',
  `order_status` varchar(50) NOT NULL DEFAULT 'Pending',
  `razorpay_order_id` varchar(100) DEFAULT NULL,
  `razorpay_payment_id` varchar(100) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `order_number` (`order_number`),
  KEY `idx_customer_id` (`customer_id`),
  KEY `idx_order_status` (`order_status`),
  KEY `idx_payment_status` (`payment_status`),
  CONSTRAINT `fk_orders_customer` FOREIGN KEY (`customer_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `orders`
--

LOCK TABLES `orders` WRITE;
/*!40000 ALTER TABLE `orders` DISABLE KEYS */;
INSERT INTO `orders` VALUES (1,'BG3C284E3EC5',3,'Raksha PM','6363831229','belur\r\nhassan','hassan','573115',NULL,NULL,100.00,'COD','Cash on Delivery','Pending',NULL,NULL,'2026-11-30 15:02:08','2026-11-30 15:02:08'),(2,'BGA45410E1C1',3,'Raksha PM','6363831229','belur\r\nhassan','hassan','573115',NULL,NULL,100.00,'COD','Cash on Delivery','Pending',NULL,NULL,'2026-11-30 15:02:49','2026-11-30 15:02:49'),(3,'BGF17BA47300',3,'Raksha PM','6363831229','belur\r\nhassan','hassan','573115',NULL,NULL,1800.00,'COD','Cash on Delivery','Pending',NULL,NULL,'2026-11-30 16:10:45','2026-11-30 16:10:45'),(4,'BG8FE879117F',3,'Raksha PM','6363831229','belur\r\nhassan','hassan','573115',NULL,NULL,1800.00,'COD','Cash on Delivery','Photo Sent',NULL,NULL,'2026-11-30 16:10:56','2026-11-30 16:15:59'),(5,'BGBC4E244470',3,'Raksha PM','7892984826','#21, chikbanavara','udupi','576213',13.0769302,77.5019190,1800.00,'UPI','Pending Verification','Completed',NULL,NULL,'2026-12-05 17:08:44','2026-12-05 17:13:50'),(6,'BGABDF35945F',3,'Raksha PM','6363831229','belur\r\nhassan','Chikka Banavara, Bangalore North, Bengaluru Urban, Karnataka, 560090, India','573115',13.0768801,77.5017336,350.00,'COD','Cash on Delivery','Packed',NULL,NULL,'2026-12-07 13:47:26','2026-12-07 13:53:48');
/*!40000 ALTER TABLE `orders` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `password_reset_requests`
--

DROP TABLE IF EXISTS `password_reset_requests`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `password_reset_requests` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `token_hash` char(64) NOT NULL,
  `otp_hash` varchar(255) NOT NULL,
  `attempts` int NOT NULL DEFAULT '0',
  `created_at` datetime NOT NULL,
  `expires_at` datetime NOT NULL,
  `used_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `token_hash` (`token_hash`),
  KEY `idx_reset_user` (`user_id`),
  KEY `idx_reset_expiry` (`expires_at`),
  CONSTRAINT `fk_reset_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `password_reset_requests`
--

LOCK TABLES `password_reset_requests` WRITE;
/*!40000 ALTER TABLE `password_reset_requests` DISABLE KEYS */;
INSERT INTO `password_reset_requests` VALUES (1,1,'8794f9cf1fda5f1c901af2e871d599818bc4df95c4800c9ce4e5f7616753c039','scrypt:32768:8:1$X60TgAAZKctq8acq$96b56fe57d9f0f4866b2abdda926ba0fe9adbe1e8f228113c2d5ed077f22d0603a3c0d4871a9528808c7f94c108169092422acdefa3f27f83ad7eeae16f9da09',0,'2026-12-09 08:43:41','2026-12-09 08:58:41','2026-12-09 08:44:12'),(2,1,'fd65e7a9327c3a66bf9d5cbb145fe4b4c24d0e4e6fddcd48e3c925b8dc7028cb','scrypt:32768:8:1$xjQOf5ZHQdtJmp4J$2ab247653da017ba427e41457b556a0630e4748c4a9e98dc2851ab5496c7d4d60257314c1abb905941786cb4ae1a773fb570d2ccce87f9fbf07ff8fc1e911311',0,'2026-12-09 08:44:12','2026-12-09 08:59:12','2026-12-09 09:08:35'),(3,3,'262e29bf766fa76ab79bdc917cdb10b17f7f1fe3368c2993996a8b9894416827','scrypt:32768:8:1$ZhcSSgqUzszJgwTE$a2a653e34b4ef48fcac6c6f19fc2ecc013d20045c55a7994814357197e39222582c9602948406f5ebc8fb749a98611f795dca6d0f1d4e2ddd3002b17ca7c2e47',0,'2026-12-09 08:44:27','2026-12-09 08:59:27','2026-12-09 08:55:04'),(4,3,'7eff0257922699aa29bbe172049f5469dfbb5143beb1b7842b37987a230f17b6','scrypt:32768:8:1$N3UMkhgD1xfSsCBY$f112c97046719a0b77bc564b8db08ce7da5055e4a76f0284b6d758ad25f8bef04d75b74cc18dd6bcd6dec1cd7abdad36653324f8f55dc9111abbffaa4bcd794b',0,'2026-12-09 08:55:04','2026-12-09 09:10:04','2026-12-09 09:12:49'),(5,1,'c40682851ffe7df3c6ddec6108983d276557f4d7472370877af78946926b5a74','scrypt:32768:8:1$tSIZTeaCRm52eCXC$614c6d428798ede39c27a1fb97309636d2b5f542ee3c97360c5740a0c4aae5538ffc625e4d46d3f3a889f6a6742d927b1484014dc06c65374d87cb247e66f167',0,'2026-12-09 09:08:35','2026-12-09 09:23:35','2026-12-09 09:10:20'),(6,3,'314b0657746a5041b122c69e87a865e2aab6ac20d75e71c4abf17701b8fa3edd','scrypt:32768:8:1$O6yvVIQndGaytDL6$74fcdb3ccf09c119467d46e4f85e90342dda4c2baf10e73cd0d46675916c2303db11c167eec413d6386cd3f1d3826c2b846c205230378f0e6d4dd734348b9fb8',0,'2026-12-09 09:12:49','2026-12-09 09:27:49','2026-12-09 09:13:28');
/*!40000 ALTER TABLE `password_reset_requests` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `products`
--

DROP TABLE IF EXISTS `products`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `products` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(150) NOT NULL,
  `description` text,
  `category` varchar(100) NOT NULL,
  `price` decimal(10,2) NOT NULL,
  `image` varchar(255) DEFAULT NULL,
  `stock` int NOT NULL DEFAULT '100',
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_product_category` (`category`),
  KEY `idx_product_active` (`is_active`),
  CONSTRAINT `chk_product_price` CHECK ((`price` >= 0)),
  CONSTRAINT `chk_product_stock` CHECK ((`stock` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=23 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `products`
--

LOCK TABLES `products` WRITE;
/*!40000 ALTER TABLE `products` DISABLE KEYS */;
INSERT INTO `products` VALUES (1,'Pretty Lily',NULL,'Flowers',250.00,'images/1.jpg',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(2,'Colorful Daisy Bouquet',NULL,'Flowers',150.00,'images/flower.jpg',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(3,'Pink Rose',NULL,'Flowers',200.00,'images/2.jpg',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(4,'Red Rose',NULL,'Flowers',200.00,'images/3.jpg',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(5,'Red & White Blossom',NULL,'Flowers',250.00,'images/4.jpg',97,1,'2026-11-25 11:22:12','2026-12-05 17:08:44'),(6,'Christmas Star Flower',NULL,'Flowers',100.00,'images/5.jpg',100,1,'2026-11-25 11:22:12','2026-12-25 19:03:23'),(7,'Pipe Cleaner Flower Kit',NULL,'Flowers',100.00,'images/6.webp',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(8,'Natural Aroma Candle Set',NULL,'Candles',250.00,'images/ca1.webp',100,1,'2026-11-25 11:22:12','2026-11-25 11:31:36'),(9,'Petal Glow - Decorative Flower Candle',NULL,'Candles',100.00,'images/ca2.jpg',95,1,'2026-11-25 11:22:12','2026-12-05 17:08:44'),(10,'Elegant Glow - Premium Decorative Candle',NULL,'Candles',100.00,'images/ca3.jpeg',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(11,'Ombre Bliss - Two-Tone Gradient Pillar Candle',NULL,'Candles',100.00,'images/ca4.jpg',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(12,'Rustic Elegance - Floral Decorated Pillar Candle',NULL,'Candles',100.00,'images/ca5.webp',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(13,'Lotus Flower Candles',NULL,'Candles',150.00,'images/ca6.webp',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(14,'Romantic Bliss - Strawberry Dessert Candle',NULL,'Candles',250.00,'images/ca7.jpg',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(15,'Eternal Bloom - Personalized Flower Gel Candle',NULL,'Candles',200.00,'images/ca8.webp',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(16,'Love Text - Personalized Decorative Candle',NULL,'Candles',100.00,'images/ca9.jpg',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(17,'Sunshine Bliss - Decorative Sunflower Candle',NULL,'Candles',150.00,'images/ca10.webp',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(18,'Romantic Bloom - Red Flower Bouquet',NULL,'Bouquets',350.00,'images/bo1.jpg',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(19,'Sunshine Bloom - Sunflower Bouquet',NULL,'Bouquets',350.00,'images/bo2.jpg',99,1,'2026-11-25 11:22:12','2026-12-07 13:47:26'),(20,'Charming Mixed Flower Bouquet',NULL,'Bouquets',450.00,'images/bo3.jpg',100,1,'2026-11-25 11:22:12','2026-11-25 11:22:12'),(21,'Multicoloured Tulip Bouquet',NULL,'Bouquets',1250.00,'images/bo4.jpg',97,1,'2026-11-25 11:22:12','2026-12-05 17:08:44'),(22,'Mini Flower Keychains - 4 Combo',NULL,'Bouquets',200.00,'images/bo5.jpg',97,1,'2026-11-25 11:22:12','2026-12-05 17:08:44');
/*!40000 ALTER TABLE `products` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `seller_requests`
--

DROP TABLE IF EXISTS `seller_requests`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `seller_requests` (
  `id` int NOT NULL AUTO_INCREMENT,
  `customer_name` varchar(100) NOT NULL,
  `product_name` varchar(150) NOT NULL,
  `quantity` int NOT NULL DEFAULT '1',
  `status` varchar(50) NOT NULL DEFAULT 'Pending',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `seller_requests`
--

LOCK TABLES `seller_requests` WRITE;
/*!40000 ALTER TABLE `seller_requests` DISABLE KEYS */;
/*!40000 ALTER TABLE `seller_requests` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `users`
--

DROP TABLE IF EXISTS `users`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `users` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `email` varchar(150) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `role` enum('customer','seller') NOT NULL DEFAULT 'customer',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `email` (`email`)
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `users`
--

LOCK TABLES `users` WRITE;
/*!40000 ALTER TABLE `users` DISABLE KEYS */;
INSERT INTO `users` VALUES (1,'raksh','maheshsudha794@gmail.com','scrypt:32768:8:1$ZQuFuqCTcdREXckz$585cc4d0098a364481dc6556697758cb0836a7faeb362df9a51f7323b29f1233c3ad4bb338fceb53ea68ed79d50dbb985c673e070001b59edb0745dd8c17e947','customer','2026-11-20 13:48:52'),(3,'Raksha PM','rakshapm12@gmail.com','scrypt:32768:8:1$qF5IttgER4k8ZSAg$50f0ee8a1b83f99b17072acead500fecc9bfb32eee386773e5682debb4b5d2860005717a1430b4b2f76ad5086fa3280796c471540b7f94cc5c4f8119e8f6d587','customer','2026-11-22 15:17:11'),(4,'Bloom and Glow','bloomandglow511@gmail.com','scrypt:32768:8:1$UCPZSoBYM9bPWf75$fd5016b174073633095f23d6677192d3707cf49ae04abedc311ec37b858b06c035a0239dd14110be73e83a0f14eb3552cd09abde999f1a3d18189b4729a3fc1f','seller','2026-11-25 13:44:51');
/*!40000 ALTER TABLE `users` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-25 19:55:10
